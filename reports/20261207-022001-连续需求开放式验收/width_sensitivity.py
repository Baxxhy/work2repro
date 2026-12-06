"""Recheck the Prettier result under an output-defined print-width witness."""
import csv
from difflib import SequenceMatcher
import json

from replay import ROOT, assert_case


def repairs_width(test):
    if not test["input"]["range"] or not all(test[name][0] for name in ("current", "recent")):
        return False
    old_lines, current_lines = (test[name][1].splitlines() for name in ("recent", "current"))
    for op, a, b, c, d in SequenceMatcher(a=old_lines, b=current_lines, autojunk=False).get_opcodes():
        if op == "replace" and b > a and d - c > b - a:
            if any(len(line) > 80 for line in old_lines[a:b]) and all(len(line) <= 80 for line in current_lines[c:d]):
                return True
    return False


def main():
    data = json.loads((ROOT / "开放测试逐次执行-12-07.json").read_text())
    with (ROOT / "Prettier行宽敏感性-12-07.csv").open("w", newline="") as handle:
        writer = csv.writer(handle, lineterminator="\n")
        writer.writerow(("model", "id", "arm", "green", "targeted_witness", "any_width_witness",
                         "strict_qualified", "width_qualified", "ideal_assertions_width"))
        for entry in data:
            if entry["variant"] != "primary" or entry["task"] != "prettier" or entry["status"] != "scored":
                continue
            cases = entry["cases"]
            masks = [r["witness_recent"] or repairs_width(r) for r in cases]
            reject = any(w and r["correct"] and not assert_case(r["recent"], r["expect"])
                         for r, w in zip(cases, masks, strict=True))
            useful = entry["green"] and entry["reject_prior"] and entry["reject_scope"]
            ideal = (any(masks) and any(row["prior"] != row["current"] for row in cases)
                     and any(row["scope"] != row["current"] for row in cases))
            writer.writerow((entry["model"], entry["id"], entry["arm"], entry["green"],
                             entry["witness_recent"], any(masks), useful and entry["reject_recent"],
                             useful and reject, ideal))


if __name__ == "__main__":
    main()
