"""Audit the original scores, then decompose comparable four-case suites."""
import argparse
from collections import Counter
import csv
import hashlib
import io
from pathlib import Path
import subprocess
import sys

BATCHES = (
    ("20261206-211821-业务关系等预算基线", "成对提示实测-12-06.csv", None,
     "arm", "valid_inputs", "correct_on_fixed", ("old_targets_touched", "old_targets"), "valid_detects"),
    ("20261206-212817-Flowr跨阶段资源约束回放", "连续需求模型检出-12-06.csv", "Flowr",
     "arm", "valid_input", "correct_checks", ("touches_prior_cap", "touches_new_cpu"), "valid_detects_both"),
    ("20261206-213519-EventQ输出变更范围核验", "模型范围验收-12-06.csv", "EventQ",
     "condition", "valid_input", "correct_on_reference", ("changed_rule_touched", "preserved_rule_touched"), "valid_detects_both"),
    ("20261206-214927-MiniCC语义交互验收", "模型组合验收-12-06.csv", "MiniCC",
     "condition", "valid_inputs", "correct_checks", ("array_touched", "object_touched"), "valid_detects_both"),
)
CATEGORIES = ("success", "selection", "assertion", "both", "invalid")


def classify(row, input_field, assertion_field, targets, fixed_case):
    if row[input_field] != "True":
        return "invalid", "", ""
    oracle = int(row[assertion_field]) == 4
    if fixed_case:
        selected = all(row[target] == "True" for target in targets)
    else:
        selected = int(row[targets[0]]) == int(row[targets[1]])
    reason = {
        (True, True): "success",
        (False, True): "selection",
        (True, False): "assertion",
        (False, False): "both",
    }[(selected, oracle)]
    return reason, int(selected), int(oracle)


def write(path, headings, rows):
    with path.open("w", newline="") as file:
        writer = csv.writer(file, lineterminator="\n")
        writer.writerow(headings)
        writer.writerows(rows)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("reports", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    source_rows, records = [], []
    for folder, csv_name, fixed_case, arm, valid, oracle, targets, metric in BATCHES:
        batch = args.reports / folder
        raw = (batch / csv_name).read_bytes()
        replay = subprocess.check_output([sys.executable, str(batch / "score.py")])
        assert replay == raw, f"Published score changed: {batch}"
        rows = list(csv.DictReader(io.StringIO(raw.decode())))
        source_rows.append((folder, csv_name, len(rows), hashlib.sha256(raw).hexdigest()))
        for row in rows:
            case = fixed_case or row["task"]
            verdict, selected, correct = classify(row, valid, oracle, targets, fixed_case)
            assert (row[metric] == "True") == (verdict == "success")
            records.append((case, row[arm], row["run"], verdict, selected, correct, folder, csv_name))
    write(args.output / "逐套失效原因-12-06.csv",
          ("project", "prompt", "run", "category", "covers_all_targets_if_oracle_fixed",
           "all_original_assertions_correct", "report", "source"), records)
    projects = sorted({r[0] for r in records})
    groups = [(name, [r for r in records if r[0] == name]) for name in projects]
    groups += [(f"all_{arm}", [r for r in records if r[1] == arm]) for arm in ("direct", "paired")]
    groups += [("all", records)]
    write(args.output / "项目与提示组统计-12-06.csv", ("slice", "total", *CATEGORIES),
          [(name, len(group), *(Counter(r[3] for r in group)[c] for c in CATEGORIES))
           for name, group in groups])
    write(args.output / "回放来源与哈希-12-06.csv", ("report", "source", "n", "sha256"), source_rows)


if __name__ == "__main__":
    main()
