"""Measure whether correctly asserted individual inputs already witness every target."""
import argparse
from collections import Counter
import csv
import json
from pathlib import Path

BATCH = "20261206-211821-业务关系等预算基线"


def load(path):
    return json.loads(path.read_text())


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("reports", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    batch = args.reports / BATCH
    native = {name: {canonical(r["settings"]): r for r in rows}
              for name, rows in load(batch / "native.json").items()}
    counters = Counter()
    with (args.output / "五项目有效见证敏感性-12-06.csv").open("w", newline="") as stream:
        columns = ("project", "arm", "run", "distinct_inputs", "targets", "selected_targets",
                   "correct_witness_targets", "all_assertions_correct")
        writer = csv.writer(stream, lineterminator="\n")
        writer.writerow(columns)
        for row in load(batch / "index.json"):
            name, arm, index = row["task"], row["arm"], row["run"]
            predicted = load(batch / f"pred-{index:02}.json")["cases"]
            keys = [canonical(r["settings"]) for r in predicted]
            target_count = len(next(iter(native[name].values()))["old"])
            if len(set(keys)) != 4:
                writer.writerow((name, arm, index, len(set(keys)), target_count, "", "", ""))
                continue
            selected, checked = set(), set()
            n_correct = 0
            for key, test in zip(keys, predicted, strict=True):
                observed = native[name][key]
                correct = canonical(test["expected"]) == canonical(observed["fixed"])
                witnesses = {i for i, value in enumerate(observed["old"])
                             if canonical(value) != canonical(observed["fixed"])}
                selected.update(witnesses)
                if correct:
                    checked.update(witnesses)
                    n_correct += 1
            writer.writerow((name, arm, index, 4, target_count, len(selected), len(checked),
                             int(n_correct == 4)))
            counters[arm, "scope"] += len(selected) == target_count
            counters[arm, "witness"] += len(checked) == target_count
            counters[arm, "whole_suite"] += n_correct == 4 and len(checked) == target_count
    for arm in ("direct", "paired"):
        print(arm, [counters[arm, name] for name in ("scope", "witness", "whole_suite")])


if __name__ == "__main__":
    main()
