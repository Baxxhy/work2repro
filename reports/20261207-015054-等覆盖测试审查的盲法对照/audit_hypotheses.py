"""Compare the supplied wrong interpretations to all archived historical outcomes."""
from collections import Counter
import csv
import json

from prepare import ROOT, hypothetical

RANGES = {
    "pandas": ("20261207-012140-需求场景预算与候选对照/hidden.json", 1),
    "pathspec": ("20261207-012140-需求场景预算与候选对照/hidden.json", 0),
    "packaging": ("20261207-012140-需求场景预算与候选对照/hidden.json", 0),
    "switch_group": ("20261207-012647-独立CLI与对象契约核验/hidden.json", 0),
    "polars": ("20261207-013305-发布记录分层取样与功能漏检/Polars补充/hidden.json", 0),
}


def main():
    with (ROOT / "错误假设全域核验-12-07.csv").open("w", newline="") as handle:
        writer = csv.writer(handle, lineterminator="\n")
        writer.writerow(("task", "inputs", "exact_outcome", "true_positive", "false_positive",
                         "false_negative", "true_negative"))
        for task, (source, index) in RANGES.items():
            table = json.loads((ROOT.parent / source).read_text())[task]
            outcomes = Counter()
            for row in table:
                prediction = hypothetical(task, row)
                target = row["controls"][index]
                outcomes["exact"] += prediction == target
                outcomes[prediction != row["ref"], target != row["ref"]] += 1
            writer.writerow((task, len(table), outcomes["exact"], outcomes[True, True],
                             outcomes[True, False], outcomes[False, True], outcomes[False, False]))


if __name__ == "__main__":
    main()
