"""Score observed endpoint records against stable, uniquely identified test outcomes."""
import argparse
from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path
import re

TEST = re.compile(r"^test (.+?)\s+\.\.\.\s+(ok|FAILED|ignored)(?:,.*)?$")
HEAD = re.compile(r"^REFERENCE_(HEAD|TREE|TAG) ([a-f0-9]{40})$", re.MULTILINE)
ENDPOINTS = ("01-start", "01-end", "02-start", "02-end")
EXPECTED = {
    "pass_to_pass": ("ok", "ok"),
    "fail_to_pass": ("FAILED", "ok"),
    "none_to_pass": ("absent", "ok"),
}


def load_run(folder, name):
    path = folder / f"{name}.log"
    data = path.read_bytes()
    log = data.decode(errors="replace")
    observed = defaultdict(list)
    for line in log.splitlines():
        match = TEST.match(line)
        if match:
            observed[match[1]].append(match[2])
    refs = dict(HEAD.findall(log))
    code = int((folder / f"{name}.exit").read_text())
    has_pass_completed = "test result:" in log
    return {
        "sha256": hashlib.sha256(data).hexdigest(),
        "commit": refs.get("HEAD"),
        "tree": refs.get("TREE"),
        "expected_commit": refs.get("TAG"),
        "git_verified": bool(refs.get("HEAD")) and refs.get("HEAD") == refs.get("TAG"),
        "exit": code,
        "test_outcomes": dict(observed),
        "duplicate_ids": {test_id: values for test_id, values in observed.items() if len(values) > 1},
        "test_run_observed": has_pass_completed,
        "test_execution_usable": bool(refs.get("HEAD")) and refs.get("HEAD") == refs.get("TAG")
        and has_pass_completed and code in (0, 101),
    }


def unique_status(run, test_id):
    if not run["test_execution_usable"]:
        return "unobservable"
    values = run["test_outcomes"].get(test_id, [])
    if len(values) > 1:
        return "ambiguous"
    return values[0] if values else "absent"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("data", type=Path)
    parser.add_argument("runs", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    runs = {name: load_run(args.runs, name) for name in ENDPOINTS}
    tests = []
    for stage in ("01", "02"):
        label = f"milestone_seed_5f5da48_1_sub-{stage}"
        path = args.data / "test_results" / label / f"{label}_classification.json"
        classification = json.loads(path.read_text())["stable_classification"]
        for category in EXPECTED:
            for test_id in sorted(set(classification[category])):
                before = unique_status(runs[f"{stage}-start"], test_id)
                after = unique_status(runs[f"{stage}-end"], test_id)
                tests.append({
                    "stage": stage,
                    "category": category,
                    "test_id": test_id,
                    "before": before,
                    "after": after,
                    "matches": (before, after) == EXPECTED[category],
                })

    print(Counter((row["stage"], row["category"], row["matches"]) for row in tests))
    source = {row["test_id"] for row in tests if row["stage"] == "01" and row["category"] in {"fail_to_pass", "none_to_pass"}}
    carryover = [
        {
            "test_id": test_id,
            "first_start": unique_status(runs["01-start"], test_id),
            "first_end": unique_status(runs["01-end"], test_id),
            "second_start": unique_status(runs["02-start"], test_id),
            "second_end": unique_status(runs["02-end"], test_id),
        }
        for test_id in sorted(source)
    ]
    result = {
        "runs": {
            name: {key: value for key, value in run.items() if key != "test_outcomes"}
            for name, run in runs.items()
        },
        "tests": tests,
        "carryover": carryover,
    }
    args.output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n")
    for name, run in runs.items():
        print(name, run["exit"], run["commit"], "unique IDs", len(run["test_outcomes"]))


if __name__ == "__main__":
    main()
