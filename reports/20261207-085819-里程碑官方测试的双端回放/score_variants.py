"""Describe version and historical-behavior controls under the same stage-two test roster."""
import argparse
from collections import Counter
import json
from pathlib import Path

from score_reference import load_run, unique_status

STAGE = "milestone_seed_5f5da48_1_sub-02"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("work", type=Path)
    parser.add_argument("roster", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    edges = json.loads(args.roster.read_text())["edges"]
    edge = next(row for row in edges if row["target"] == STAGE)
    inputs = [
        ("image-start", "offline-runs", "02-start"),
        ("metadata-start", "metadata-runs", "02-start"),
        ("image-end", "offline-runs", "02-end"),
        ("metadata-end", "metadata-runs", "02-end"),
        ("simulated-nested-regression", "offline-runs", "02-nested-negative"),
    ]
    outcomes = {}
    for name, run_folder, stem in inputs:
        if not (args.work / run_folder / f"{stem}.exit").exists():
            continue
        run = load_run(args.work / run_folder, stem)
        old = {test_id: unique_status(run, test_id) for test_id in edge["source_advancement"]}
        new = {test_id: unique_status(run, test_id) for test_id in edge["target_advancement"]}
        outcomes[name] = {
            "run": {key: value for key, value in run.items() if key != "test_outcomes"},
            "previous_advancement": old,
            "current_advancement": new,
        }
        print(name, run["exit"], "previous", dict(Counter(old.values())), "current", dict(Counter(new.values())))
    args.output.write_text(json.dumps(outcomes, ensure_ascii=False, indent=2) + "\n")


if __name__ == "__main__":
    main()
