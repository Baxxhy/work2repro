"""Re-execute the full ripgrep input cohort and vary only its observation window."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from itertools import product
import json
import os
from pathlib import Path
from random import Random
from selectors import DefaultSelector, EVENT_READ
import subprocess
from time import monotonic

ROOT = Path(__file__).resolve().parent
VERSIONS = ("14.1.1", "15.0.0", "15.1.0")
WINDOWS_MS = (150, 400, 750)


def parse_matches(data, json_output):
    lines = data.decode("ascii", errors="backslashreplace").split("\n")[:-1]
    if not json_output:
        return lines, []
    matches = [value["data"] for line in lines if (value := json.loads(line))["type"] == "match"]
    return (
        [match["lines"]["text"].removesuffix("\n") for match in matches],
        [submatch["replacement"]["text"] for match in matches
         for submatch in match["submatches"] if "replacement" in submatch],
    )


def measure(binary, case, window_ms):
    args = [str(binary), "--no-config", "--color=never"]
    if case["buffer"] == "line":
        args.append("--line-buffered")
    if case["json"]:
        args.append("--json")
    if case["replace"] is not None:
        args.extend(["--replace", case["replace"]])
    args.extend(["-e", case["pattern"], "-"])
    started = monotonic()
    early = bytearray()
    first_read = None
    with subprocess.Popen(
        args, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
        env={"LC_ALL": "C", "PATH": "/usr/bin:/bin"},
    ) as process:
        try:
            process.stdin.write(case["input"].encode("ascii"))
            process.stdin.flush()
        except BrokenPipeError:
            pass
        flushed = monotonic()
        deadline = flushed + window_ms / 1000
        with DefaultSelector() as selector:
            selector.register(process.stdout, EVENT_READ)
            while (remaining := deadline - monotonic()) > 0 and selector.select(remaining):
                chunk = os.read(process.stdout.fileno(), 65536)
                if not chunk:
                    break
                if first_read is None:
                    first_read = monotonic()
                early.extend(chunk)
        closing = monotonic()
        try:
            rest, error = process.communicate(timeout=5)
        except subprocess.TimeoutExpired:
            process.kill()
            process.communicate()
            return {"exit": None, "error": "timeout"}
        ended = monotonic()
    if process.returncode not in (0, 1):
        return {"exit": process.returncode, "error": error.decode(errors="replace")}
    final_lines, replacements = parse_matches(early + rest, case["json"])
    early_lines, _ = parse_matches(early, case["json"])
    return {
        "exit": process.returncode,
        "final_lines": final_lines,
        "final_replacements": replacements,
        "early_count": len(early_lines),
        "open_ms": round((closing - flushed) * 1000, 3),
        "elapsed_ms": round((ended - started) * 1000, 3),
        "first_read_ms": None if first_read is None else round((first_read - flushed) * 1000, 3),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("binaries", type=Path)
    parser.add_argument("--workers", type=int, default=12)
    args = parser.parse_args()
    source = json.loads(args.source.read_text())
    old_replay = source["replay"]
    inputs = sorted(old_replay[VERSIONS[0]])
    assert len(inputs) == 93 and all(set(entries) == set(inputs) for entries in old_replay.values())
    cases = {key: json.loads(key) for key in inputs}
    for version in VERSIONS:
        response = subprocess.check_output([args.binaries / version / "rg", "--version"], text=True)
        assert response.splitlines()[0].split()[:2] == ["ripgrep", version]
    tasks = list(product(VERSIONS, inputs, WINDOWS_MS, (1, 2)))
    Random(20261207).shuffle(tasks)

    def run(task):
        version, key, window, repetition = task
        observations = measure(args.binaries / version / "rg", cases[key], window)
        return {"version": version, "case": key, "window_ms": window, "repeat": repetition, **observations}

    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        output = list(pool.map(run, tasks))
    output.sort(key=lambda row: (row["version"], row["case"], row["window_ms"], row["repeat"]))
    (ROOT / "时序窗口逐次原生复跑-12-07.json").write_text(json.dumps(output, ensure_ascii=False, indent=2) + "\n")
    print(f"{len(inputs)} inputs, {len(output)} process executions")


if __name__ == "__main__":
    main()
