"""Summarize anchored history replay by project, task, model, and prompt."""
from collections import Counter, defaultdict
import csv
from pathlib import Path

ROOT = Path(__file__).resolve().parent
PROJECT = {
    "all_unique": "more-itertools", "split_before": "more-itertools",
    "interleave_evenly": "more-itertools", "packaging_493": "packaging",
    "packaging_561": "packaging", "packaging_712": "packaging", "pathspec_144": "python-pathspec",
}
COLUMNS = ("all", "invalid", "scored", "assertions", "correct", "green_reference", "green_authority",
           "green_without_detection", "no_witness", "reached", "success")


def main():
    groups = defaultdict(Counter)
    with (ROOT / "逐套历史回放-12-07.csv").open() as source:
        for row in csv.DictReader(source):
            keys = (("all", "total"), ("task", row["task"]), ("project", PROJECT[row["task"]]),
                    ("model", row["model"]), ("arm", row["arm"]),
                    ("model_arm", f"{row['model']} {row['arm']}"))
            for key in keys:
                counts = groups[key]
                counts["all"] += 1
                if row["status"] != "scored":
                    counts["invalid"] += 1
                    continue
                counts["scored"] += 1
                counts["assertions"] += 4
                counts["correct"] += int(row["correct"])
                green = int(row["correct"]) == 4
                reached = int(row["reached"]) > 0
                counts["green_reference"] += int(row["accepts_fixed"]) == 4
                counts["green_authority"] += green
                counts["green_without_detection"] += green and not reached
                counts["no_witness"] += not reached
                counts["reached"] += reached
                counts["success"] += row["successful"] == "True"
    with (ROOT / "项目任务分组统计-12-07.csv").open("w", newline="") as out:
        writer = csv.writer(out, lineterminator="\n")
        writer.writerow(("group", "name", *COLUMNS))
        for (group, name), counts in sorted(groups.items()):
            writer.writerow((group, name, *(counts[col] for col in COLUMNS)))


if __name__ == "__main__":
    main()
