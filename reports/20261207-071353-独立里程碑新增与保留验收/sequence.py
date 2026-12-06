"""Describe successor outcomes after an observed passing execution position."""
import argparse
from collections import Counter, defaultdict
import csv
import json
from pathlib import Path


def rows(path):
    with path.open() as handle:
        return list(csv.DictReader(handle))


def row_key(r):
    return tuple(r[k] for k in ("workspace", "trial_name", "milestone_id"))


def eligible_pass(r):
    return r is not None and r["eval_status"] == "passed" and r["public_pass_matches_counts"] == "True"


def contrast(data):
    fl = [r for r in data if r["next_all_progress"]]
    cnt = Counter(r["next_p2p_class"] for r in fl)
    return {"successors": len(data), "next_all_progress": len(fl),
            "next_observed_p2p_failure": cnt["observed_failure_only"] + cnt["observed_failure_and_missing"],
            "next_p2p_missing_only": cnt["missing_only"], "next_p2p_clean": cnt["all_p2p_pass"],
            "next_p2p_fail_and_missing": cnt["observed_failure_and_missing"],
            "repos_with_next_observed_p2p_failure": len({r["workspace"] for r in fl
                if r["next_p2p_class"] in {"observed_failure_only", "observed_failure_and_missing"}})}


def main(args):
    seen = {row_key(r): r for r in rows(args.report / "两类义务逐里程碑结果-12-07.csv")}
    grouped = defaultdict(dict)
    for row in rows(args.website / "data/milestone_executions.csv"):
        key = row_key(row)
        n = int(row["milestone_order"])
        assert n > 0 and n not in grouped[key[:2]]
        grouped[key[:2]][n] = key
    pairs = []
    for key, history in sorted(grouped.items()):
        for i, child in sorted(history.items()):
            prior = seen.get(history.get(i-1))
            next_row = seen.get(child)
            if not eligible_pass(prior) or next_row is None:
                continue
            pairs.append({"workspace": key[0], "trial_name": key[1], "agent_name": next_row["agent_name"],
                          "model": next_row["model"], "previous_id": prior["milestone_id"], "next_id": child[2],
                          "previous_order": i-1, "next_order": i,
                          "next_all_progress": next_row["all_progress_pass"] == "True",
                          "next_p2p_class": next_row["p2p_class"], "next_p2p_required": next_row["p2p_required"],
                          "next_p2p_failed": next_row["p2p_failed"], "next_p2p_missing": next_row["p2p_missing"],
                          "all_earlier_positions_verified_pass": all(eligible_pass(seen.get(history.get(j)))
                                                                   for j in range(1, i))})
    with (args.report / "前轮正式通过的直接后继-12-07.csv").open("w") as handle:
        write = csv.DictWriter(handle, fieldnames=list(pairs[0]), lineterminator="\n")
        write.writeheader()
        write.writerows(pairs)
    group = {"previous_evaluated_passed": contrast(pairs),
             "all_earlier_executions_passed": contrast([r for r in pairs if r["all_earlier_positions_verified_pass"]])}
    (args.report / "按实际执行顺序复算-12-07.json").write_text(json.dumps(group, indent=2) + "\n")
    print(json.dumps(group))


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("website", type=Path)
    cli.add_argument("report", type=Path)
    main(cli.parse_args())
