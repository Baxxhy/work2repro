"""Separate historical full-version comparisons from controlled phase removals."""
from collections import Counter, defaultdict
from itertools import combinations
import csv

from score import ROOT, tables

SOURCES = {
    "逐套盲测结果": "Luna",
    "逐套复核对照": "Luna",
    "第二模型结果": "Sol",
}


def write(name, columns, rows):
    with (ROOT / name).open("w", newline="") as handle:
        writer = csv.writer(handle, lineterminator="\n")
        writer.writerow(columns)
        writer.writerows(rows)


def main():
    baselines = []
    for task, (_, table) in tables().items():
        masks = [(ref != new) + 2 * (ref != kept) for ref, new, kept in table.values()]
        counts = Counter()
        for suite in combinations(masks, 4):
            a, b, c, d = suite
            counts[a | b | c | d] += 1
        baselines.append((task, len(masks), sum(m in (1, 3) for m in masks),
                          sum(m in (2, 3) for m in masks), sum(counts.values()), counts[3]))
    write("连续需求四例穷举-12-07.csv",
          ("task", "inputs", "new_witnesses", "preserved_witnesses", "four_case_suites",
           "both_witnesses"), baselines)
    model_rows = defaultdict(Counter)
    for name, model in SOURCES.items():
        with (ROOT / f"{name}-12-07.csv").open() as handle:
            for row in csv.DictReader(handle):
                counts = model_rows[row["task"], model, row["arm"]]
                counts["test_suites"] += 1
                if row["phase"] != "scored" or row["correct"] != "4":
                    continue
                counts["green"] += 1
                counts["both"] += row["success"] == "True"
                if row["valid_reject_change"] == "True" and row["valid_reject_retain"] == "False":
                    counts["new_only"] += 1
                    counts["old_input_missed"] += row["touch_retain"] == "False"
    metrics = ("test_suites", "green", "both", "new_only", "old_input_missed")
    write("连续需求测试逐任务核算-12-07.csv", ("task", "model", "arm", *metrics),
          ((*group, *(c[m] for m in metrics)) for group, c in sorted(model_rows.items())))


if __name__ == "__main__":
    main()
