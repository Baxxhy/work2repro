"""Controlled assignment to a command status on the existing cancellation branch."""
import argparse
from collections import Counter
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tarfile

from build_matrix import direct
from trace_cancel import CASES, ROOT

OPTIONS = {"force_success": "ExitSuccess", "force_interrupted": "ExitInterrupted"}
RELATIVE = "src/real_command_runner.cc"
ORIGINAL = "    if (interrupted)\n      return false;"


def stage(work, name, value):
    destination = work / name
    destination.mkdir(exist_ok=False)
    with tarfile.open(work / "ninja-v1.13.0.tar.gz") as archive:
        archive.extractall(destination, filter="data")
    project = destination / "ninja-1.13.0"
    file = project / RELATIVE
    source = file.read_text()
    assert source.count(ORIGINAL) == 1
    content = source.replace(
        ORIGINAL, f"    if (interrupted) {{\n      result->status = {value};\n      return false;\n    }}", 1
    )
    file.write_text(content)
    process = subprocess.run(
        [sys.executable, "configure.py", "--bootstrap", "--debug"], cwd=project,
        env={**os.environ, "CXXFLAGS": "-g -O0 -fno-omit-frame-pointer"},
        text=True, capture_output=True,
    )
    if process.returncode:
        raise RuntimeError(process.stderr[-1200:])
    return project / "ninja", {
        "replacement": value, "source_before": hashlib.sha256(source.encode()).hexdigest(),
        "source_after": hashlib.sha256(content.encode()).hexdigest(),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("work", type=Path)
    args = parser.parse_args()
    work = args.work.resolve()
    binaries = {"O0_original": work / "ninja-1.13.0" / "ninja"}
    changes = {}
    for name, value in OPTIONS.items():
        binaries[name], changes[name] = stage(work, name, value)
    records = []
    for name, binary in binaries.items():
        for case in CASES:
            for repeat in (1, 2):
                records.append({"build": name, "repeat": repeat, **direct(binary, case)})
    payload = {"interventions": changes, "runs": records}
    text = json.dumps(payload, ensure_ascii=False, indent=2) + "\n"
    (ROOT / "取消状态干预逐次结果-12-07.json").write_text(text)
    for key in binaries:
        subset = [row for row in records if row["build"] == key and row["case"].startswith("interrupt")]
        print(key, dict(Counter((row["exit"], row["message"]) for row in subset)))


if __name__ == "__main__":
    main()
