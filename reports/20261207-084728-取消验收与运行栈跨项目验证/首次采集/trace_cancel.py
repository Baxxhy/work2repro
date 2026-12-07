"""Capture Ninja's actual wait stack before a controlled, graceful cancellation."""
import argparse
from collections import Counter
import json
import os
from pathlib import Path
import re
import signal
import subprocess
import sys
import tempfile
import time

ROOT = Path(__file__).resolve().parent
VERSIONS = ("1.13.0", "1.13.2")
CASES = {"complete": None, "dry_run": None, "interrupt_int": signal.SIGINT, "interrupt_term": signal.SIGTERM}
FRAMES = re.compile(r"^\s*>\s+(.+?)\([^)]*\) \[(0x[0-9a-f]+)\]")
WAIT = re.compile(r"^\d+\.\d+ (ppoll|pselect6|poll|select)\(.*<([0-9.]+)>$")
SIG = re.compile(r"^\d+\.\d+ --- (SIGINT|SIGTERM) \{")
ELF_LINE = re.compile(r"^(.*?\.(?:cc|h)):(\d+)(?:\s|$)")


def program_location(binary, offsets, source):
    segment_output = subprocess.check_output(["readelf", "-lW", binary], text=True)
    segments = []
    for line in segment_output.splitlines():
        values = line.split()
        if values and values[0] == "LOAD" and "E" in values[6:-1]:
            start, address, size = (int(values[index], 16) for index in (1, 2, 4))
            segments.append((start, start + size, address - start))
    assert segments
    virtual = []
    for offset in offsets:
        for start, end, adjustment in segments:
            if start <= offset < end:
                virtual.append(hex(offset + adjustment))
                break
    if not virtual:
        return []
    lines = subprocess.check_output(["addr2line", "-afiC", "-e", binary, *virtual], text=True).splitlines()
    frames = []
    for function, line in zip(lines, lines[1:]):
        if match := ELF_LINE.match(line):
            path = Path(match[1])
            if path.is_absolute():
                if not path.is_relative_to(source):
                    continue
                path = path.relative_to(source)
            if not (source / path).is_file():
                continue
            entry = {"path": path.as_posix(), "line": int(match[2]), "function": function}
            if entry not in frames:
                frames.append(entry)
    return frames[:5]


def parse_trace(content, binary):
    waits = []
    current = None
    previous = None
    seen = []
    signal_wait = None
    for line in content.splitlines():
        if match := WAIT.match(line):
            current = {"name": match[1], "duration": float(match[2]),
                       "interrupted": ("EINTR" in line or "ERESTART" in line), "offsets": []}
            waits.append(current)
            previous = current
        elif frame := FRAMES.match(line):
            if current is not None and Path(frame[1]) == binary:
                current["offsets"].append(int(frame[2], 16))
        elif match := SIG.match(line):
            seen.append(match[1])
            if previous is not None and previous["interrupted"]:
                signal_wait = previous
            current = None
        else:
            current = None
            previous = None
    return waits, seen, signal_wait


def fixture(root, case):
    worker = (
        "from pathlib import Path\n"
        "import sys, time\n"
        "Path('started').write_text('yes')\n"
        "time.sleep(float(sys.argv[1]))\n"
        "Path('built.txt').write_text('keep this artifact\\n')\n"
    )
    (root / "worker.py").write_text(worker)
    pause = 2 if CASES[case] else 0.10
    (root / "build.ninja").write_text(
        f"rule generate\n  command = /usr/bin/python3 worker.py {pause}\nbuild built.txt: generate\n"
    )


def trace(binary, source, case):
    with tempfile.TemporaryDirectory(prefix="ninja-cancel-witness-") as directory:
        root = Path(directory)
        fixture(root, case)
        driver = "from pathlib import Path; import os,sys; Path('pid').write_text(str(os.getpid())); os.execv(sys.argv[1],sys.argv[1:])"
        arguments = ["strace", "-ff", "-k", "-ttt", "-T", "-e",
                     "trace=ppoll,pselect6,poll,select,wait4,waitid,kill", "-o", str(root / "trace"),
                     sys.executable, "-I", "-c", driver, str(binary), "built.txt"]
        if case == "dry_run":
            arguments.insert(-1, "-n")
        signum = CASES[case]
        with subprocess.Popen(arguments, cwd=root, start_new_session=True, stdout=subprocess.PIPE,
                              stderr=subprocess.PIPE, text=True, env={"PATH": "/usr/bin:/bin", "LC_ALL": "C"}) as runner:
            deadline = time.monotonic() + 5
            startup = root / ("started" if signum else "pid")
            while not startup.exists() and runner.poll() is None and time.monotonic() < deadline:
                time.sleep(0.005)
            assert (root / "pid").exists(), "target process ID marker missing"
            pid = int((root / "pid").read_text())
            if signum:
                assert startup.exists() and runner.poll() is None, "work did not start"
                time.sleep(0.06)
                assert runner.poll() is None and os.getpgid(pid) == runner.pid
                os.kill(pid, signum)
            try:
                stdout, stderr = runner.communicate(timeout=10)
            except subprocess.TimeoutExpired:
                os.killpg(runner.pid, signal.SIGKILL)
                runner.communicate()
                raise
        waits, signals, targeted = parse_trace((root / f"trace.{pid}").read_text(), binary)
        longest = max(waits, key=lambda item: item["duration"], default=None)
        anchored = program_location(binary, targeted["offsets"], source) if targeted else []
        plain = program_location(binary, longest["offsets"], source) if longest else []
        artifact = root / "built.txt"
        return {
            "case": case, "exit": runner.returncode, "started": (root / "started").exists(),
            "signal_sent": signum.name if signum else None,
            "signal_seen": signals, "artifact": artifact.read_text() if artifact.exists() else None,
            "message": "interrupted by user" in stdout + stderr, "waits": waits,
            "event_frames": anchored, "longest_wait_frames": plain,
        }


def oracle(source):
    target = "src/real_command_runner.cc"
    lines = (source / target).read_text().splitlines()
    indices = [i for i, line in enumerate(lines, 1) if "bool interrupted = subprocs_.DoWork();" in line]
    assert len(indices) == 1
    return target, indices[0]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("work", type=Path)
    args = parser.parse_args()
    results = []
    for version in VERSIONS:
        source = (args.work / f"ninja-{version}").resolve()
        binary = source / "ninja"
        path, expected = oracle(source)
        for case in CASES:
            for repeat in (1, 2, 3):
                result = trace(binary, source, case)
                for kind in ("event", "longest_wait"):
                    frames = result[f"{kind}_frames"]
                    result[f"{kind}_matches"] = next((
                        i for i, row in enumerate(frames, 1)
                        if row["path"] == path and abs(row["line"] - expected) <= 2
                    ), None)
                results.append({"version": version, "repeat": repeat, **result})
    serial = json.dumps(results, ensure_ascii=False, indent=2) + "\n"
    (ROOT / "取消逐次运行与栈帧-12-07.json").write_text(serial)
    for version in VERSIONS:
        for case in CASES:
            selected = [row for row in results if (row["version"], row["case"]) == (version, case)]
            print(version, case, [(row["exit"], row["started"], row["event_matches"],
                                  row["longest_wait_matches"]) for row in selected])


if __name__ == "__main__":
    main()
