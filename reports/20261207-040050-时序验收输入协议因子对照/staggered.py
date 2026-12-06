"""Measure two writes to an open pipe before collecting final ripgrep output."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from itertools import product
import json
import os
from pathlib import Path
from selectors import DefaultSelector, EVENT_READ
import subprocess
from time import monotonic

from replay import ROOT, VERSIONS


def read_window(reader):
    collected = bytearray()
    with DefaultSelector() as selector:
        selector.register(reader, EVENT_READ)
        deadline = monotonic() + 0.5
        while (remaining := deadline - monotonic()) > 0 and selector.select(remaining):
            block = os.read(reader.fileno(), 65536)
            if not block:
                break
            collected.extend(block)
    return bytes(collected)


def observe(executable, control):
    flag = "--block-buffered" if control == "block_control" else "--line-buffered"
    pattern = "miss" if control == "no_match" else "match"
    with subprocess.Popen([executable, "--no-config", "--color=never", flag, "-e", pattern, "-"],
                          stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                          stderr=subprocess.PIPE) as proc:
        proc.stdin.write(b"match first\nnoise first\n")
        proc.stdin.flush()
        first = read_window(proc.stdout)
        proc.stdin.write(b"noise second\nmatch second\n")
        proc.stdin.flush()
        second = read_window(proc.stdout)
        tail, stderr = proc.communicate(timeout=5)
    return dict(first=first.decode().splitlines(), second=second.decode().splitlines(),
                final=(first + second + tail).decode().splitlines(), exit=proc.returncode,
                stderr=stderr.decode())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("binary_root", type=Path)
    args = parser.parse_args()
    tasks = list(product(VERSIONS, ("line", "block_control", "no_match"), range(1, 7)))
    with ThreadPoolExecutor(max_workers=12) as pool:
        results = list(pool.map(lambda task: observe(args.binary_root / task[0] / "rg", task[1]), tasks))
    for (version, control, _), result in zip(tasks, results, strict=True):
        immediate = control == "line" and version != "15.0.0"
        assert result == {
            "first": ["match first"] if immediate else [],
            "second": ["match second"] if immediate else [],
            "final": [] if control == "no_match" else ["match first", "match second"],
            "exit": int(control == "no_match"), "stderr": "",
        }, (version, control, result)
    rows = [dict(version=version, control=control, repeat=repeat, **result)
            for (version, control, repeat), result in zip(tasks, results, strict=True)]
    (ROOT / "分批写入结果.json").write_text(json.dumps(rows, indent=2) + "\n")
    print(f"All {len(rows)} observations matched the frozen expectations")


if __name__ == "__main__":
    main()
