"""Run the same cancellation fixture against both build provenance and tracing."""
import argparse
from collections import Counter
import hashlib
import json
import os
from pathlib import Path
import signal
import subprocess
import tempfile
import time

from trace_cancel import CASES, ROOT, fixture, trace


def direct(binary, case):
    with tempfile.TemporaryDirectory(prefix="ninja-cancel-untraced-") as location:
        folder = Path(location)
        fixture(folder, case)
        args = [str(binary), "built.txt"]
        if case == "dry_run":
            args.insert(1, "-n")
        signum = CASES[case]
        with subprocess.Popen(args, cwd=folder, start_new_session=True, stdout=subprocess.PIPE,
                              stderr=subprocess.PIPE, text=True, env={"PATH": "/usr/bin:/bin", "LC_ALL": "C"}) as proc:
            if signum:
                deadline = time.monotonic() + 5
                while not (folder / "started").is_file() and proc.poll() is None and time.monotonic() < deadline:
                    time.sleep(0.005)
                assert (folder / "started").is_file()
                time.sleep(0.06)
                assert proc.poll() is None
                os.kill(proc.pid, signum)
            try:
                stdout, stderr = proc.communicate(timeout=10)
            except subprocess.TimeoutExpired:
                os.killpg(proc.pid, signal.SIGKILL)
                proc.communicate()
                raise
        artifact = folder / "built.txt"
        return {
            "case": case, "exit": proc.returncode, "started": (folder / "started").is_file(),
            "signal_sent": signum.name if signum else None, "artifact": artifact.read_text() if artifact.exists() else None,
            "message": "interrupted by user" in stdout + stderr,
        }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("work", type=Path)
    parser.add_argument("official", type=Path)
    args = parser.parse_args()
    work = args.work.resolve()
    binaries = []
    for version in ("1.13.0", "1.13.2"):
        source = work / f"ninja-{version}"
        binaries += [
            (f"official-{version}", args.official / "ninja" / f"v{version}" / "ninja", source),
            (f"O0-{version}", source / "ninja", source),
        ]
    release = work / "releaseflags" / "ninja-1.13.0"
    binaries.append(("O2-1.13.0", release / "ninja", release))
    fingerprints = {name: hashlib.sha256(binary.read_bytes()).hexdigest()
                    for name, binary, _ in binaries}
    rows = []
    for name, binary, source in binaries:
        for traced in (False, True):
            for case in CASES:
                for repeat in (1, 2):
                    result = trace(binary.resolve(), source, case) if traced else direct(binary.resolve(), case)
                    assert result["started"] == (case != "dry_run")
                    if case == "complete":
                        assert result["artifact"] == "keep this artifact\n" and result["exit"] == 0
                    elif case == "dry_run":
                        assert result["artifact"] is None and result["exit"] == 0
                    else:
                        assert result["artifact"] is None and result["signal_sent"] == CASES[case].name
                        if traced:
                            assert result["signal_sent"] in result["signal_seen"]
                    rows.append({"binary": name, "traced": traced, "repeat": repeat, **result})
    assert len(rows) == 80
    output = {"binary_sha256": fingerprints, "rows": rows}
    (ROOT / "构建来源与跟踪逐次对照-12-07.json").write_text(json.dumps(output, ensure_ascii=False, indent=2) + "\n")
    for name, _, _ in binaries:
        for traced in (False, True):
            selected = [row for row in rows if row["binary"] == name and row["traced"] == traced
                        and row["case"].startswith("interrupt")]
            print(name, "traced" if traced else "direct", dict(Counter(row["exit"] for row in selected)),
                  "event_frames", sum(bool(row.get("event_frames")) for row in selected))


if __name__ == "__main__":
    main()
