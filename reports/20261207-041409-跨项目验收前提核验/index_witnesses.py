"""Locate archived checker call sites for each previously selected witness."""
import argparse
import collections
import csv
from functools import lru_cache
import hashlib
import json
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parent
CALL = re.compile(r'^\s*(?:check\w*|emit_case|pass|fail|skip)\s')


def sha(value):
    return hashlib.sha256(value.encode()).hexdigest()


@lru_cache
def load(path):
    return path.read_text().splitlines() if path.is_file() else None


def locate(path, scenario):
    lines = load(path)
    if lines is None:
        return []
    term = '"' + scenario + '"'
    return [(i, line.strip()) for i, line in enumerate(lines, 1) if term in line and CALL.match(line)]


def write_csv(path, rows):
    with path.open("w") as out:
        writer = csv.DictWriter(out, fieldnames=rows[0].keys(), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("extraction", type=Path)
    parser.add_argument("candidate_dir", type=Path)
    parser.add_argument("previous_register", type=Path)
    args = parser.parse_args()
    original = args.candidate_dir / "严格候选与规则追溯线索-12-07.json"
    registry = list(csv.DictReader(args.previous_register.open()))
    pending = {(r["trial"], int(r["round"])) for r in registry if r["status"] == "待原生复跑"}
    catalog = {r["name"]: r["task_id"] for r in csv.DictReader(
        (args.candidate_dir / "任务纳入范围-12-07.csv").open())}
    assert len(pending) == 31

    rows = []
    for candidate in json.loads(original.read_text())["strict"]:
        task, trial, step = (candidate[k] for k in ("task", "trial", "round"))
        root = Path("evocodebench_wtraj") / catalog[task] / "steps"
        prior, current = (root / f"round-{r}" / "tests" / "test.sh" for r in (step - 1, step))
        for origin, requirement, scenario in candidate["witness_keys"]:
            a, b = (locate(args.extraction / script, scenario) for script in (prior, current))
            if a and b:
                status = "same_call_lines" if [s for _, s in a] == [s for _, s in b] else "call_lines_changed"
            else:
                status = "literal_not_found"
            rows.append(dict(
                task=task, trial=trial, round=step, pending=(trial, step) in pending,
                origin=origin, requirement=requirement, scenario=scenario, static_status=status,
                prior_file=str(prior), prior_lines=[i for i, _ in a], prior_line_hashes=[sha(s) for _, s in a],
                current_file=str(current), current_lines=[i for i, _ in b],
                current_line_hashes=[sha(s) for _, s in b]
            ))
    assert len(rows) == 353
    write_csv(ROOT / "候选断言源码索引-12-07.csv", rows)
    print(json.dumps({scope: collections.Counter(row["static_status"] for row in rows if include(row))
                      for scope, include in (("remaining", lambda r: r["pending"]),
                                             ("all", lambda r: True))}, indent=2))


if __name__ == "__main__":
    main()
