"""Run with the authors' test2nl.csv to check individual rows, or without it to check totals."""
import csv
import sys
from collections import Counter, defaultdict
from pathlib import Path

levels = ("low", "medium", "high")
with Path(__file__).with_name("Sakura项目分布-12-20.csv").open(encoding="utf-8") as f:
    rows = list(csv.DictReader(f))
counts = {r["project_name"]: Counter({k: int(r[k]) for k in levels}) for r in rows}
assert len(rows) == len(counts) == 20
assert all(d["low"] == d["medium"] == d["high"] > 0 for d in counts.values())
assert all(sum(v[k] for v in counts.values()) == 488 for k in levels)
print("20 projects, 488 per level, 1464 descriptions by project totals")
if len(sys.argv) == 2:
    ids = set()
    groups = defaultdict(Counter)
    actual = defaultdict(Counter)
    with open(sys.argv[1], encoding="utf-8-sig", newline="") as f:
        for r in csv.DictReader(f):
            p = r["project_name"]
            key = (p, r["qualified_class_name"], r["method_signature"])
            lv = r["abstraction_level"]
            assert all(key) and lv in levels and r["description"].strip()
            assert r["id"] and r["id"] not in ids
            ids.add(r["id"])
            groups[key][lv] += 1
            actual[p][lv] += 1
    assert len(ids) == 1464 and len(groups) == 488 and counts == actual
    assert all(d == Counter(levels) for d in groups.values())
    print("checked row IDs, description presence, matched triplets and all project totals")
