"""Replay finite match tests against official ripgrep releases."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from itertools import product
import json
import os
from pathlib import Path
from selectors import DefaultSelector, EVENT_READ
import subprocess
from time import monotonic

ROOT = Path(__file__).resolve().parent
VERSIONS = ("14.1.1", "15.0.0", "15.1.0")
CHECKS = ("final_lines", "final_replacements", "early_count")
FIELDS = {"input", "pattern", "json", "replace", "buffer", *CHECKS}


def validate(case):
    if not isinstance(case, dict) or case.keys() != FIELDS:
        return False
    if not isinstance(case["input"], str) or not isinstance(case["pattern"], str):
        return False
    if not case["input"].endswith("\n") or not 1 <= case["input"].count("\n") <= 4:
        return False
    if case["buffer"] not in ("default", "line") or type(case["json"]) is not bool:
        return False
    replacement = case["replace"]
    if replacement is not None and not isinstance(replacement, str):
        return False
    for value in (case["input"], case["pattern"], replacement or ""):
        if len(value) > 256 or any(not (c in "\n\r\t" or 32 <= ord(c) < 127) for c in value):
            return False
    for key in CHECKS[:2]:
        expectation = case[key]
        if expectation is not None and (
            not isinstance(expectation, list) or len(expectation) > 128
            or not all(isinstance(item, str) for item in expectation)
        ):
            return False
    if case["final_replacements"] is not None and not case["json"]:
        return False
    early = case["early_count"]
    return any(case[key] is not None for key in CHECKS) and (
        early is None or type(early) is int and 0 <= early <= 4
    )


def match_events(data, mode):
    lines = data.decode("ascii", errors="backslashreplace").split("\n")[:-1]
    if not mode:
        return lines, []
    matches = [event["data"] for line in lines if (event := json.loads(line))["type"] == "match"]
    return (
        [match["lines"]["text"].removesuffix("\n") for match in matches],
        [submatch["replacement"]["text"] for match in matches
         for submatch in match["submatches"] if "replacement" in submatch],
    )


def execute(exe, case):
    args = [str(exe), "--no-config", "--color=never"]
    if case["buffer"] == "line":
        args.append("--line-buffered")
    if case["json"]:
        args.append("--json")
    if case["replace"] is not None:
        args.extend(["--replace", case["replace"]])
    args.extend(["-e", case["pattern"], "-"])

    with subprocess.Popen(args, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                          stderr=subprocess.PIPE) as child:
        early = bytearray()
        try:
            child.stdin.write(case["input"].encode("ascii"))
            child.stdin.flush()
        except BrokenPipeError:
            pass
        with DefaultSelector() as selector:
            selector.register(child.stdout, EVENT_READ)
            deadline = monotonic() + 0.75
            while (remaining := deadline - monotonic()) > 0 and selector.select(remaining):
                chunk = os.read(child.stdout.fileno(), 65536)
                if not chunk:
                    break
                early.extend(chunk)
        try:
            rest, err = child.communicate(timeout=5)
        except subprocess.TimeoutExpired:
            child.kill()
            child.communicate()
            return {"exit": None, "error": "timeout"}
    if child.returncode not in (0, 1):
        return {"exit": child.returncode, "error": err.decode(errors="replace")}
    final_lines, final_replacements = match_events(early + rest, case["json"])
    early_lines, _ = match_events(early, case["json"])
    return dict(exit=child.returncode, final_lines=final_lines,
                final_replacements=final_replacements, early_count=len(early_lines))


def identity(case):
    return json.dumps({key: value for key, value in case.items() if key not in CHECKS},
                      sort_keys=True)


def references():
    common = dict(input="one\nwarn abc\nend\n", pattern="warn", json=False, replace=None,
                  buffer="line", final_lines=["warn abc"], final_replacements=None, early_count=1)
    return {
        "baseline_early": common,
        "default_buffer": dict(common, buffer="default", early_count=0),
        "non_match": dict(common, pattern="missing", final_lines=[], early_count=0),
        "new_operation": dict(common, json=True, replace="MASK", buffer="default",
                              final_replacements=["MASK"], early_count=None),
        "combined_operation": dict(common, json=True, replace="MASK", final_replacements=["MASK"]),
        "projection_control": dict(common, json=True),
    }


def projection(case):
    if case["json"] and case["replace"] is not None and (case["early_count"] or 0) > 0:
        return dict(case, replace=None, final_lines=None, final_replacements=None)
    return None


def load_suites():
    for entry in json.loads((ROOT / "prompts.json").read_text()):
        row = {key: value for key, value in entry.items() if key != "prompt"}
        raw = ROOT / row["model"] / f"raw-{row['id']:02}.txt"
        try:
            proposals = json.loads(raw.read_text().strip().removeprefix("```json").removesuffix("```"))
        except (FileNotFoundError, json.JSONDecodeError):
            proposals = None
        cases = proposals if isinstance(proposals, list) and len(proposals) == 4 else []
        yield dict(row, cases=[case if validate(case) else None for case in cases])


def run(binary_root):
    suites = list(load_suites())
    control = references()
    cases = list(control.values())
    cases.extend(case for row in suites for case in row["cases"] if case is not None)
    cases.extend(projected for case in list(cases) if (projected := projection(case)) is not None)
    inputs = {identity(case): case for case in cases}
    tasks = [(version, key, repeat) for version, key, repeat in product(VERSIONS, inputs, range(2))]
    with ThreadPoolExecutor(max_workers=15) as pool:
        observations = list(pool.map(
            lambda task: execute(binary_root / task[0] / "rg", inputs[task[1]]), tasks
        ))
    replay = {version: {} for version in VERSIONS}
    for (version, key, _), value in zip(tasks, observations, strict=True):
        replay[version].setdefault(key, []).append(value)
    data = dict(controls=control, suites=suites, replay=replay)
    (ROOT / "逐项重放.json").write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n")
    print(len(inputs), len(tasks))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("binary_root", type=Path)
    run(parser.parse_args().binary_root)
