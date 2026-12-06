"""Score the model choices separately from observed MiniCC interpreter behavior."""
from collections import defaultdict
import csv
from itertools import combinations
import json
from pathlib import Path
import sys

root = Path(__file__).resolve().parent
by_case = defaultdict(dict)
for item in json.loads((root / "逐程序原生输出-12-06.json").read_text()):
    key = item["binding"], item["action"]
    by_case[key][item["binary"]] = item["printed"]
    if item["binary"] in ("round5", "round8"):
        assert item["expected"] == item["printed"]

assert len(by_case) == 12
controls = ("array_snapshot", "object_snapshot")
relevance = {key: tuple(values[v] != values["round8"] for v in controls) for key, values in by_case.items()}


def detects(keys):
    return tuple(any(relevance[key][dimension] for key in keys) for dimension in range(2))


writer = csv.writer(sys.stdout, lineterminator="\n")
if "--enumerate" in sys.argv:
    suites = list(combinations(sorted(by_case), 4))
    strong = sum(all(detects(suite)) for suite in suites)
    writer.writerow(["suites", "touches_both_controls", "touches_both_with_ordinary_control"])
    writer.writerow([len(suites), strong, sum(all(detects(suite)) and any(key[0] == "ordinary" for key in suite) for suite in suites)])
    sys.exit()

writer.writerow(["run", "condition", "valid_inputs", "correct_checks", "array_touched", "object_touched",
                 "ordinary_control", "paired", "valid_detects_both", "reason"])
for entry in json.loads((root / "index.json").read_text()):
    i = entry["run"]
    try:
        cases = json.loads((root / f"pred-{i:02}.json").read_text())["cases"]
        keys = [(case["binding"], case["action"]) for case in cases]
        if len(keys) != 4 or len(set(keys)) != 4:
            raise ValueError("non-distinct inputs")
        if any(type(case["printed"]) is not int for case in cases):
            raise ValueError("non-integer prediction")
        correct = sum(by_case[key]["round8"] == case["printed"] for key, case in zip(keys, cases, strict=True))
        array, obj = detects(keys)
        ordinary = any(key[0] == "ordinary" for key in keys)
        paired = all(sum(v != w for v, w in zip(a, b)) == 1 for a, b in zip(keys[::2], keys[1::2]))
        writer.writerow([i, entry["condition"], True, correct, array, obj, ordinary, paired,
                         correct == 4 and array and obj, ""])
    except (TypeError, OSError, ValueError, KeyError) as error:
        writer.writerow([i, entry["condition"], False, "", "", "", "", "", False, type(error).__name__])
