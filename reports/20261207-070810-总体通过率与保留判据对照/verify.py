"""Cross-check all published aggregation cells independently from the paired CSV."""
from collections import Counter
import csv
import json
from pathlib import Path
import sys


def kv(row):
    return row["task"], row["model"], row["trial"], int(row["round"])


def main(root):
    with (root / "四六零对逐轮对照-12-07.csv").open() as f:
        rows = list(csv.DictReader(f))
    assert len({kv(r) for r in rows}) == 460
    reports = json.loads((root / "主结果-12-07.json").read_text())
    main_counts = reports["main"]
    classified = Counter(r["candidate_evidence"] for r in rows)
    assert classified == {"confirmed_regression": 13, "other_reason": 6, "pending": 18, "no_flag": 423}
    assert sum(int(r["old_loss"]) for r in rows) == 353
    for r in rows:
        a, b, ok_before, ok_after, n_before, n_after = map(int, (
            r["old_pass_before"], r["old_pass_after"], r["passes_before"], r["passes_after"],
            r["size_before"], r["size_after"]))
        assert r["stage_count_drop"] == str(ok_before > ok_after)
        assert r["stage_rate_drop"] == str(ok_before * n_after > ok_after * n_before)
        assert r["matched_old_rate_drop"] == str(a > b)
    cases = [r for r in rows if r["candidate_evidence"] != "no_flag"]
    validated = [r for r in cases if r["candidate_evidence"] == "confirmed_regression"]
    for gate in ("stage_count_drop", "stage_rate_drop", "matched_old_rate_drop"):
        lost = sum(r[gate] == "False" for r in cases)
        known = sum(r[gate] == "False" for r in validated)
        unmatched = sum(r[gate] == "True" and r["candidate_evidence"] == "no_flag" for r in rows)
        assert lost == main_counts[f"{gate}_loss_pairs_with_no_signal"]
        assert known == main_counts[f"{gate}_known_regressions_with_no_signal"]
        assert unmatched == main_counts[f"{gate}_signal_without_flip"]
    with (root / "各项目与汇总信号-12-07.csv").open() as f:
        by_project = list(csv.DictReader(f))
    assert len(by_project) == 19
    assert sum(int(r["pairs"]) for r in by_project) == 460
    assert sum(int(r["old_loss_pairs"]) for r in by_project) == 37
    assert sum(int(r["confirmed_regression"]) for r in by_project) == 13
    assert next(r["pairs"] for r in by_project if r["task"] == "flowr-workflow-orchestrator") == "0"
    with (root / "去除单项目敏感性-12-07.csv").open() as f:
        omitted = list(csv.DictReader(f))
    for r in omitted:
        rest = [x for x in rows if x["task"] != r["excluded_task"]]
        assert len(rest) == int(r["pairs"])
        assert sum(int(x["old_loss"]) > 0 for x in rest) == int(r["old_loss_pairs"])
    print("Validated all 460 pair identities, 3 gate inequalities, and project aggregations.")


if __name__ == "__main__":
    main(Path(sys.argv[1]))
