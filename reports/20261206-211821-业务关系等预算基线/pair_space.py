"""Compare admissible subsets under paired and unrestricted selection, without expected labels."""
from collections import Counter
import csv
from itertools import combinations
import json
from pathlib import Path
import sys


def adjacent(a, b):
    return sum(a[k] != b[k] for k in a) == 1


def can_pair(settings):
    first = settings[0]
    return any(
        adjacent(first, second) and adjacent(*[r for j, r in enumerate(settings[1:]) if j != i])
        for i, second in enumerate(settings[1:])
    )


data = json.loads(Path(__file__).with_name("native.json").read_text())
writer = csv.writer(sys.stdout, lineterminator="\n")
writer.writerow(["task", "total_unrestricted", "detect_unrestricted", "total_pairable", "detect_pairable",
                 "old_versions", "distinctive_settings"])
for name, rows in data.items():
    total = Counter()
    old_versions = len(rows[0]["old"])
    for suite in combinations(rows, 4):
        hit = all(any(r["fixed"] != r["old"][i] for r in suite) for i in range(old_versions))
        total["all"] += 1
        total["all_hit"] += hit
        if can_pair([r["settings"] for r in suite]):
            total["pairs"] += 1
            total["pairs_hit"] += hit
    distinctive = sum(any(r["fixed"] != actual for actual in r["old"]) for r in rows)
    writer.writerow([name, total["all"], total["all_hit"], total["pairs"], total["pairs_hit"],
                     old_versions, distinctive])
