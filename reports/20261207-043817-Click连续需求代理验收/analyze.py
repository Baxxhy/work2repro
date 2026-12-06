"""Summarize frozen contract verdicts and the unrestricted upstream comparison."""
from collections import Counter, defaultdict
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def main():
    data = json.loads((ROOT / "连续两轮原始观察-12-07.json").read_text())
    official = json.loads((ROOT / "官方四版逐项回执-12-07.json").read_text())
    rows = data["children"]
    old, latest = official["8.2.0"]["old"], official["8.4.1"]["old"]
    deliberate_scope = {k: dict(legacy=v, latest=latest[k]) for k, v in old.items() if v != latest[k]}
    parent_needed = sum(bool(a["new_failed"]) for a in data["parents"].values())
    targets = {group: [] for group in ("declared_contract", "literal_latest", "latest_only_rejection",
                                      "latest_only_acceptance", "old_regression_after_new", "problem")}
    by_parent = defaultdict(dict)
    for row in rows:
        by_parent[row["source_id"]][row["arm"]] = row
        if "problem" in row:
            targets["problem"].append(dict(id=row["id"], problem=row["problem"]))
            continue
        if row["new_failed"]:
            continue
        scope_pass = not row["old_failed"]
        latest_pass = not row["old_differences_from_latest"]
        if scope_pass:
            targets["declared_contract"].append(row["id"])
        else:
            targets["old_regression_after_new"].append(dict(id=row["id"], failures=row["old_failed"]))
        if latest_pass:
            targets["literal_latest"].append(row["id"])
        if scope_pass and not latest_pass:
            targets["latest_only_rejection"].append(row["id"])
        if not scope_pass and latest_pass:
            targets["latest_only_acceptance"].append(row["id"])

    comparison = Counter()
    for pairs in by_parent.values():
        success = []
        for arm in ("standard", "preservation"):
            row = pairs[arm]
            success.append("problem" not in row and not row["old_failed"] and not row["new_failed"])
        comparison[tuple(success)] += 1
    data = dict(parent_needed=parent_needed, parent_already_satisfied=len(by_parent) - parent_needed,
                upstream_changed_legacy=deliberate_scope,
                paired={str(k): comparison[k] for k in ((True, True), (True, False), (False, True), (False, False))},
                outcomes=targets)
    print(json.dumps(data, indent=2))
    (ROOT / "需求口径与配对统计-12-07.json").write_text(json.dumps(data, indent=2) + "\n")


if __name__ == "__main__":
    main()
