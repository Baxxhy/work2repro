"""Score observed behavior against the predeclared release contracts."""
from collections import defaultdict
import csv
import json
from pathlib import Path
import sys


COMPACT = '{"catalog":[1,2]}\n'
EVENTS = [[[[0], 7], [[1], 8], [[1]]]]
JQ_EDGES = [("jq-1.7.1", "jq-1.8.0"), ("jq-1.8.0", "jq-1.8.1")]
NINJA_EDGES = [("v1.12.1", "v1.13.0"), ("v1.13.0", "v1.13.1"), ("v1.13.1", "v1.13.2")]


def jq_pass(case, row, fixed_scope):
    if case in {"compact", "indent_zero"}:
        valid = row["exit"] == 0 and row["parsed"] == {"catalog": [1, 2]}
        if case == "indent_zero" and fixed_scope and row["version"] != "jq-1.7.1":
            return valid and "\n" in row["stdout"].rstrip("\n")
        return valid and row["stdout"] == COMPACT
    if case == "reduce" and fixed_scope and row["version"] != "jq-1.8.0":
        return None
    expected = {"trim": ["a", "b", "", "", "c d"], "reduce": 8,
                "stream_newline": EVENTS, "stream_eof": EVENTS, "stream_empty": [[[[], []]]]}[case]
    return row["exit"] == 0 and row["parsed"] == expected


def verdict(row, fixed_scope):
    case = row["case"]
    if row["tool"] == "jq":
        return jq_pass(case, row, fixed_scope)
    if case == "compdb_targets":
        return row["exit"] == 0 and row["selected"] == ["a.out"]
    if case == "complete":
        return row["exit"] == 0 and row["artifact"] == "keep this artifact\n"
    if case == "dry_run":
        return None if fixed_scope else row["exit"] == 0
    if not row["started"] or row["signal_sent"] is None:
        return None
    return row["exit"] != 0 and row["artifact"] is None


def transition(before, after):
    if before is None or after is None:
        return "not_comparable"
    if before == after:
        return "both_pass" if before else "both_fail"
    return "lost" if before else "gained"


def main(path):
    data = json.loads((path / "两项目逐次原生执行-12-07.json").read_text())
    grouping = defaultdict(list)
    for r in data["runs"]:
        grouping[(r["tool"], r["version"], r["case"])].append({k: v for k, v in r.items() if k != "repeat"})
    assert len(grouping) == 41
    assert all(len(g) == 3 for g in grouping.values())
    phase = {}
    mixed = []
    for key, group in grouping.items():
        legacy = {verdict(row, False) for row in group}
        current = {verdict(row, True) for row in group}
        exit_code = {row["exit"] for row in group}
        if len(legacy) != 1 or len(current) != 1 or len(exit_code) != 1:
            mixed.append(key)
        get = lambda values: next(iter(values)) if len(values) == 1 else None
        phase[key] = {"legacy": get(legacy), "current": get(current), "exit": get(exit_code),
                      "ok_exit": all(row["exit"] == 0 for row in group),
                      "starts": sum(row.get("started", False) for row in group),
                      "writes": sum(row.get("artifact") is not None for row in group)}
    table = []
    for tool, edges in (("ninja", NINJA_EDGES), ("jq", JQ_EDGES)):
        for before, after in edges:
            for case in sorted({elem[2] for elem in phase if elem[0] == tool}):
                left, right = phase[tool, before, case], phase[tool, after, case]
                table.append({"tool": tool, "case": case, "before": before, "after": after,
                              "before_exit": left["exit"], "after_exit": right["exit"],
                              "before_worker_starts": left["starts"], "after_worker_starts": right["starts"],
                              "before_artifacts": left["writes"], "after_artifacts": right["writes"],
                              "exit_code_unchanged": left["exit"] == right["exit"],
                              "raw_status": transition(left["ok_exit"], right["ok_exit"]),
                              "same_old_assertion": transition(left["legacy"], right["legacy"]),
                              "current_scope_and_observation": transition(left["current"], right["current"])})
    with (path / "相邻版本判据对照-12-07.csv").open("w") as f:
        out = csv.DictWriter(f, list(table[0]), lineterminator="\n")
        out.writeheader()
        out.writerows(table)
    observations = [{"tool": k[0], "version": k[1], "case": k[2], **r} for k, r in phase.items()]
    (path / "版本条件判定-12-07.json").write_text(json.dumps({"conditions": observations, "mixed": mixed}, indent=2) + "\n")
    print(json.dumps({"conditions": len(phase), "adjacent_comparisons": len(table), "mixed": mixed}))


if __name__ == "__main__":
    main(Path(sys.argv[1]))
