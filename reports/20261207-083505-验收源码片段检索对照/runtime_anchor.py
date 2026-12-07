"""Locate the runtime path of an actual bounded stdin read in a debug build."""
import argparse
import json
import os
from pathlib import Path
import re
from selectors import DefaultSelector, EVENT_READ
import subprocess
import tempfile
from time import monotonic, sleep

from retrieve import ROOT

READ = re.compile(r"^(?:\d+\s+)?\d+\.\d+ read\(0, .* = -?\d+.*<([0-9.]+)>$")
FRAME = re.compile(r"^\s*>\s+(.+?)\([^)]*\) \[(0x[0-9a-f]+)\]")
LOCATION = re.compile(r"^(.*?\.rs):(\d+)(?:\s|$)")


def executable_segments(binary):
    raw = subprocess.check_output(["readelf", "-lW", binary], text=True)
    segments = []
    for line in raw.splitlines():
        values = line.split()
        if not values or values[0] != "LOAD" or "E" not in values[6:-1]:
            continue
        start, virtual, size = [int(values[index], 16) for index in (1, 2, 4)]
        segments.append((start, start + size, virtual - start))
    assert segments
    return segments


def resolve_frames(binary, offsets, source):
    virtual = []
    for offset in offsets:
        for start, end, adjustment in executable_segments(binary):
            if start <= offset < end:
                virtual.append(hex(offset + adjustment))
                break
    if not virtual:
        return []
    lines = subprocess.check_output(["addr2line", "-afiC", "-e", binary, *virtual], text=True).splitlines()
    frames = []
    for function, line in zip(lines, lines[1:]):
        location = LOCATION.match(line)
        if not location:
            continue
        raw, line_number = location.groups()
        path = Path(raw)
        if path.is_absolute():
            if not path.is_relative_to(source):
                continue
            path = path.relative_to(source)
        if not (source / path).is_file():
            continue
        entry = {"path": path.as_posix(), "line": int(line_number), "function": function}
        if entry not in frames:
            frames.append(entry)
    return frames


def traced(binary, source):
    payload = b"INFO first\nWARN selected\n"
    with tempfile.TemporaryDirectory(prefix="rg-read-anchor-") as directory:
        work = Path(directory)
        log = work / "read.log"
        args = ["strace", "-f", "-ttt", "-T", "-k", "-e", "trace=read", "-o", str(log),
                str(binary), "--no-config", "--line-buffered", "WARN", "-"]
        with subprocess.Popen(args, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                              stderr=subprocess.PIPE, env={"PATH": "/usr/bin:/bin", "LC_ALL": "C"}) as proc:
            proc.stdin.write(payload)
            proc.stdin.flush()
            established = monotonic() + 8
            while monotonic() < established:
                if log.exists() and 'read(0, "INFO first' in log.read_text():
                    break
                sleep(0.01)
            else:
                raise RuntimeError("the child did not complete its initial stdin read")
            early = b""
            start = monotonic()
            with DefaultSelector() as selector:
                selector.register(proc.stdout, EVENT_READ)
                while (time_left := start + 0.25 - monotonic()) > 0 and selector.select(time_left):
                    chunk = os.read(proc.stdout.fileno(), 4096)
                    if not chunk:
                        break
                    early += chunk
            late, err = proc.communicate(timeout=10)
        assert proc.returncode == 0, err.decode(errors="replace")
        calls = []
        active = None
        for line in log.read_text().splitlines():
            if match := READ.match(line):
                active = {"seconds": float(match[1]), "offsets": []}
                calls.append(active)
            elif line.lstrip().startswith(">"):
                frame = FRAME.search(line)
                if active is not None and frame and Path(frame[1]) == binary:
                    active["offsets"].append(int(frame[2], 16))
            else:
                active = None
    assert calls
    stalled = max(calls, key=lambda item: item["seconds"])
    return {
        "before_close": early.decode(), "after_close": late.decode(),
        "stdin_reads": calls, "longest_stdin_read": stalled["seconds"],
        "project_frames": resolve_frames(binary, stalled["offsets"], source),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("binary", type=Path)
    parser.add_argument("source", type=Path)
    args = parser.parse_args()
    binary, source = args.binary.resolve(), args.source.resolve()
    runs = [traced(binary, source) for _ in range(4)]
    replay = json.loads((ROOT / "源码行标签-12-07.json").read_text())["ripgrep_timing"]
    label = replay[0]
    for run in runs:
        assert run["before_close"] == "" and run["after_close"] == "WARN selected\n"
        assert run["longest_stdin_read"] >= 0.08
        run["gold_frame_at_same_read"] = any(
            frame["path"] == label["path"] and abs(frame["line"] - label["line"]) <= 2
            for frame in run["project_frames"]
        )
    text = json.dumps(runs, ensure_ascii=False, indent=2) + "\n"
    (ROOT / "运行栈源码锚点-12-07.json").write_text(text)
    print(text, end="")


if __name__ == "__main__":
    main()
