"""Score fixed observations and update only the matched historical candidate."""
from collections import defaultdict
import csv
import json
from pathlib import Path
import sys


def score(row):
    t = row["tensors"]
    common = [row["exit"] == 0]
    if row["case"] == "two":
        return [len(t["weights"]["step_changes"]) == 1,
                t["weights"]["convergence"] == "converging"]
    if row["case"] == "four":
        return [t["weights"]["convergence"] == "converging", t["weights"]["stability_score"] > 0]
    if row["case"] == "mean":
        return common + [0.7 < t["w"]["stability_score"] < 0.8, t["w"]["convergence"] == "converging"]
    if row["case"] == "zero":
        return common + [t["w"]["convergence"] == "converging", t["w"]["stability_score"] == 1]
    if row["case"] == "equal":
        return [t["weights"]["convergence"] == "stable", row["overall"] == "mixed"]
    assert row["case"] == "mixed"
    return common + [t["stable_t"]["convergence"] == "stable", t["conv_a"]["convergence"] == "converging",
                     row["overall"] == "converging"]


def main(root, previous):
    evidence = json.loads((root / "逐次漂移复跑-12-07.json").read_text())
    groups = defaultdict(list)
    for run in evidence["runs"]:
        groups[run["version"], run["case"]].append({k: v for k, v in run.items() if k != "repeat"})
    assert len(groups) == 18
    summary = []
    for (version, case), rows in groups.items():
        assert len(rows) == 3 and rows[0] == rows[1] == rows[2]
        row = rows[0]
        checks = score(row)
        summary.append({"version": version, "scenario": case, "executions": len(rows),
                        "passed": sum(checks), "checks": len(checks), "overall": row["overall"],
                        "tensor_results": json.dumps({k: [t["convergence"], t["stability_score"]]
                                                      for k, t in row["tensors"].items()})})
        if case == "two":
            assert checks == [True, version != "round8"]
        if version != "round7" and case != "two":
            assert all(checks)
    base, later, fixed = [evidence["builds"][key] for key in ("round7", "round8", "round8-one-step")]
    assert base.keys() == later.keys() == fixed.keys()
    assert {key for key in base if len({base[key], later[key], fixed[key]}) != 1} == {"drift.go"}
    for case in ("four", "mean", "zero", "mixed", "equal"):
        lhs, rhs = [groups[version, case][0] for version in ("round8", "round8-one-step")]
        assert lhs["tensors"] == rhs["tensors"] and lhs["overall"] == rhs["overall"]
    with (root / "判据配对-12-07.csv").open("w") as f:
        writer = csv.DictWriter(f, lineterminator="\n", fieldnames=list(summary[0]))
        writer.writeheader()
        writer.writerows(summary)
    with previous.open() as f:
        rows = list(csv.DictReader(f))
    row, = [row for row in rows if row["trial"].endswith("__neUMa8H") and row["round"] == "8"]
    assert row["status"] == "待原生复跑"
    row["status"] = "已复跑的旧边界义务退化"
    row["evidence"] = "相同两个检查点时，单个非零步由 converging 变 stable；仅恢复单步分支，同时保留已测第8轮新行为。"
    pending = [row for row in rows if row["status"] == "待原生复跑"]
    assert len(rows) == 37 and len(pending) == 22
    with (root / "三十七个候选更新-12-07.csv").open("w") as f:
        writer = csv.DictWriter(f, lineterminator="\n", fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    print(f"{len(evidence['runs'])} native invocations in 18 groups, 3 identical replicas per group")
    print(f"{len(rows)-len(pending)}/{len(rows)} adjudicated, {len(pending)} unresolved")


if __name__ == "__main__":
    main(Path(sys.argv[1]), Path(sys.argv[2]))
