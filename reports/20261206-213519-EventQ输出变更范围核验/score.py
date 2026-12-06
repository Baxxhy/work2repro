"""Score whole-suite conformance and report whether each witness touches the changed or retained behavior."""
from collections import defaultdict
import csv
from itertools import combinations
import json
from pathlib import Path
import sys

root = Path(__file__).resolve().parent
outputs = ("summary_total", "open_index", "audit_indices")
roles = ("round10", "old_summary_only", "policy_rewrites_state")


def selected_key(case):
    if type(case["warm"]) is not bool:
        raise ValueError("warm type")
    return case["timeline"], case["warm"], case["policy"]


def payload(case):
    summary, last, audit = (case[field] for field in outputs)
    if type(summary) is not int or type(last) is not int:
        raise ValueError("summary or state type")
    if not isinstance(audit, list) or len(audit) != 3 or any(type(v) is not int for v in audit):
        raise ValueError("audit type")
    return summary, last, tuple(audit)


native = defaultdict(dict)
for row in json.loads((root / "原生公开输出-12-06.json").read_text()):
    native[selected_key(row)][row["binary"]] = payload(row)
assert len(native) == 30
differences = {}
for case, binaries in native.items():
    assert all(role in binaries for role in roles)
    assert binaries["old_summary_only"][1:] == binaries["round10"][1:]
    assert binaries["policy_rewrites_state"][0] == binaries["round10"][0]
    differences[case] = tuple(binaries[r] != binaries["round10"] for r in roles[1:])

writer = csv.writer(sys.stdout, lineterminator="\n")
if "--scope-controls" in sys.argv:
    writer.writerow(["observation", "normal_accept", *(role + "_reject" for role in roles[1:])])

    def summary_valid(key, role):
        return native[key][role][0] == native[key]["round10"][0]

    def preserved_valid(key, role):
        default = native[key[:2] + ("gap",)][role]
        return native[key][role][1:] == default[1:]

    for label, predicate in (
        ("summary_only", summary_valid),
        ("preserved_relation_only", preserved_valid),
        ("combined", lambda key, role: summary_valid(key, role) and preserved_valid(key, role)),
    ):
        correct = sum(predicate(key, "round10") for key in native)
        rejected = [sum(not predicate(key, role) for key in native) for role in roles[1:]]
        writer.writerow([label, correct, *rejected])
    sys.exit()
if "--enum" in sys.argv:
    total = [sum(value[i] for value in differences.values()) for i in range(2)]
    baselines = defaultdict(int)
    for suite in combinations(differences, 4):
        baselines["all"] += 1
        baselines["both"] += all(any(differences[key][i] for key in suite) for i in range(2))
    writer.writerow(["states", "touches_change", "touches_preservation", "four_case_suites", "suites_detect_both"])
    writer.writerow([len(native), *total, baselines["all"], baselines["both"]])
else:
    writer.writerow(["run", "condition", "valid_input", "correct_on_reference", "changed_rule_touched",
                     "preserved_rule_touched", "paired", "valid_detects_both", "reason"])
    for entry in json.loads((root / "index.json").read_text()):
        i = entry["run"]
        try:
            cases = json.loads((root / f"pred-{i:02}.json").read_text())["cases"]
            keys = [selected_key(case) for case in cases]
            if len(keys) != 4 or len(set(keys)) != 4:
                raise ValueError("exactly four different states required")
            correct = sum(native[key]["round10"] == payload(case) for key, case in zip(keys, cases, strict=True))
            change, retain = [any(differences[key][j] for key in keys) for j in range(2)]
            paired = all(sum(a != b for a, b in zip(x, y)) == 1 for x, y in zip(keys[::2], keys[1::2]))
            writer.writerow([i, entry["condition"], True, correct, change, retain, paired,
                             correct == 4 and change and retain, ""])
        except (ValueError, TypeError, KeyError, OSError) as error:
            writer.writerow([i, entry["condition"], False, "", "", "", "", False, type(error).__name__])
