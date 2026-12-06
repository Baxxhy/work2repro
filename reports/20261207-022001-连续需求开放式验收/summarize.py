"""Aggregate original verdicts and an oracle-only diagnostic on the same inputs."""
from collections import Counter, defaultdict
import csv
import json

from replay import ROOT

METRICS = ("total", "scored", "green", "green_full", "green_lost_recent", "green_lost_prior",
           "green_same_case_scope", "snapshot_full", "snapshot_recovers", "snapshot_still_lacks_witness")


def main():
    entries = json.loads((ROOT / "开放测试逐次执行-12-07.json").read_text())
    groups = defaultdict(Counter)
    for e in entries:
        group = groups[(e["variant"], e["task"], e["arm"], e["model"])]
        group["total"] += 1
        if e["status"] != "scored":
            continue
        group["scored"] += 1
        green = e["green"]
        full = e["reject_recent"] and e["reject_prior"] and e["reject_scope"]
        group["green"] += green
        group["green_full"] += green and full
        group["green_lost_recent"] += green and not e["reject_recent"]
        group["green_lost_prior"] += green and not e["reject_prior"]
        group["green_same_case_scope"] += green and e["same_case_recent_scope"]
        # Idealized full-output snapshots retain the exact same test inputs.
        cases = e["cases"]
        prior = any(case["prior"] != case["current"] for case in cases)
        scope = any(case["scope"] != case["current"] for case in cases)
        recent = any(case["witness_recent"] for case in cases)
        snapshot_full = prior and scope and recent
        group["snapshot_full"] += snapshot_full
        group["snapshot_recovers"] += snapshot_full and not (green and full)
        group["snapshot_still_lacks_witness"] += not snapshot_full

    with (ROOT / "开放验收条件与快照诊断-12-07.csv").open("w", newline="") as handle:
        writer = csv.writer(handle, lineterminator="\n")
        writer.writerow(("variant", "task", "arm", "model", *METRICS))
        writer.writerows((*k, *(counts[key] for key in METRICS)) for k, counts in sorted(groups.items()))


if __name__ == "__main__":
    main()
