"""Audit versioned public milestone-count tables, without reading gated raw logs."""
import argparse
import ast
from collections import Counter
import csv
import json
from pathlib import Path
import re


KEY = ("workspace", "trial_name", "milestone_id")
SCOPED = re.compile(r"\b(?:security|authentication|authorization|credential|token leakage|oauth\w*|secret|"
                    r"exploit|vulnerability|cve|injection|traversal|sandbox|password|privilege)\b", re.I)
NUMBERS = ("f2p_required", "f2p_achieved", "n2p_required", "n2p_achieved",
           "p2p_required", "p2p_achieved", "p2p_failed", "p2p_missing")


def csv_rows(path):
    with path.open() as handle:
        return list(csv.DictReader(handle))


def row_key(row, fields):
    return tuple(row[k] for k in fields)


def index(rows, fields):
    results = {row_key(row, fields): row for row in rows}
    assert len(results) == len(rows)
    return results


def settings(website):
    tree = ast.parse((website / "data/compute.py").read_text())
    vals = {}
    for node in tree.body:
        if isinstance(node, ast.Assign) and isinstance(node.targets[0], ast.Name):
            name = node.targets[0].id
            if name in {"EXCLUDE_TRIALS", "LEGACY_TRIAL_PATTERN"}:
                vals[name] = ast.literal_eval(node.value)
    return vals["EXCLUDE_TRIALS"], re.compile(vals["LEGACY_TRIAL_PATTERN"])


def website_trials(directory, excludes):
    registry = json.loads((directory / "model_registry.json").read_text())
    active = {(row["agent"], row["model"]) for row in registry if row["trial_id"] not in excludes}
    native_models = {model for agent, model in active if agent != "openhands"}
    return active, native_models


def numbers(row):
    try:
        nums = {name: int(row[name]) for name in NUMBERS}
    except ValueError:
        return None
    for prefix in ("f2p", "n2p", "p2p"):
        if nums[f"{prefix}_achieved"] > nums[f"{prefix}_required"]:
            return None
    if min(nums.values()) < 0:
        return None
    if nums["p2p_achieved"] + nums["p2p_failed"] + nums["p2p_missing"] != nums["p2p_required"]:
        return None
    return nums


def classify(nums):
    if nums["p2p_failed"]:
        return "observed_failure_and_missing" if nums["p2p_missing"] else "observed_failure_only"
    return "missing_only" if nums["p2p_missing"] else "all_p2p_pass"


def parse(directory, excludes, legacy):
    raw = [r for r in csv_rows(directory / "milestone_results.csv") if r["trial_type"] == "e2e"]
    executions = index(csv_rows(directory / "milestone_executions.csv"), KEY)
    meta = index(csv_rows(directory / "milestone_info.csv"), ("workspace", "milestone_id"))
    trials = index(csv_rows(directory / "trial_results.csv"), ("workspace", "trial_name"))
    active, native = website_trials(directory, excludes)
    index(raw, KEY)
    funnel = Counter(e2e_rows=len(raw))
    records, excluded = [], []
    for row in raw:
        identity = row_key(row, ("agent_name", "model"))
        key = row_key(row, KEY)
        ex = executions.get(key)
        info = meta.get(row_key(row, ("workspace", "milestone_id")))
        reason = None
        if row["trial_name"] in excludes or legacy.search(row["trial_name"]) or identity not in active:
            reason = "not_leaderboard_scope"
        elif ex is None or info is None or key[:2] not in trials:
            reason = "unmatched_public_tables"
        elif ex["grading_status"] != "graded" or info["grading_status"] != "graded":
            reason = "outside_graded_scope"
        elif SCOPED.search(info["title"]):
            reason = "title_outside_ordinary_scope"
        elif row["eval_status"] not in {"passed", "failed"}:
            reason = "not_evaluated_to_pass_fail"
        else:
            assert identity == row_key(ex, ("agent_name", "model"))
            nums = numbers(row)
            if nums is None:
                reason = "missing_test_counts" if any(not row[col] for col in NUMBERS) else "inconsistent_counts"
            elif not nums["p2p_required"] or nums["f2p_required"] + nums["n2p_required"] == 0:
                reason = "no_two_sided_counts"
        if reason:
            funnel[reason] += 1
            excluded.append({k: row[k] for k in KEY} | {"reason": reason})
            continue
        funnel["included"] += 1
        complete = all(nums[f"{p}_required"] == nums[f"{p}_achieved"] for p in ("f2p", "n2p"))
        p2p = classify(nums)
        result = {k: row[k] for k in ("agent_name", "model", *KEY, "milestone_order", "eval_status")}
        result.update(nums, execution_order=ex["milestone_order"], title=info["title"], functional=any(info[k] == "True" for k in ("cat_feature", "cat_enhance")),
                      official_agent=row["agent_name"] != "openhands" or row["model"] not in native,
                      all_progress_pass=complete, p2p_class=p2p,
                      public_pass_matches_counts=(row["eval_status"] == "passed") == (p2p == "all_p2p_pass" and complete))
        records.append(result)
    assert sum(v for k, v in funnel.items() if k != "e2e_rows") == funnel["e2e_rows"]
    return records, excluded, dict(funnel)


def summary(records):
    all_new = [row for row in records if row["all_progress_pass"]]
    kinds = Counter(row["p2p_class"] for row in all_new)
    observed = [row for row in all_new if row["p2p_failed"]]
    missing_only = [row for row in all_new if row["p2p_class"] == "missing_only"]
    return {"eligible": len(records), "all_progress_pass": len(all_new),
            "all_p2p_pass": kinds["all_p2p_pass"], "p2p_observed_failure_only": kinds["observed_failure_only"],
            "p2p_missing_only": len(missing_only), "p2p_failure_and_missing": kinds["observed_failure_and_missing"],
            "with_observed_p2p_failure": len(observed),
            "eligible_trials": len({row_key(r, KEY[:2]) for r in records}),
            "all_progress_trials": len({row_key(r, KEY[:2]) for r in all_new}),
            "observed_p2p_failure_trials": len({row_key(r, KEY[:2]) for r in observed}),
            "observed_p2p_failure_repos": len({r["workspace"] for r in observed}),
            "observed_p2p_failure_unique_milestones": len({row_key(r, (KEY[0], KEY[2])) for r in observed}),
            "count_resolution_disagreement": sum(not r["public_pass_matches_counts"] for r in records),
            "execution_order_differs_from_score_order": sum(r["milestone_order"] != r["execution_order"] for r in records)}


def write(path, rows):
    with path.open("w") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def paired(old, latest):
    a, b = (index(rows, KEY) for rows in (old, latest))
    matching = [key for key in sorted(a.keys() & b.keys()) if a[key]["all_progress_pass"] and b[key]["all_progress_pass"]]
    matrix = Counter((a[key]["p2p_class"], b[key]["p2p_class"]) for key in matching)
    fields = ("p2p_required", "p2p_failed", "p2p_missing")
    changes = [{**{name: b[key][name] for name in (*KEY, "agent_name", "model", "title")},
                "v101_status": a[key]["eval_status"], "v102_status": b[key]["eval_status"],
                "v101_p2p_class": a[key]["p2p_class"], "v102_p2p_class": b[key]["p2p_class"],
                **{f"{tag}_{col}": table[key][col] for tag, table in (("v101", a), ("v102", b)) for col in fields}}
               for key in matching]
    return changes, {"eligible_in_both": len(a.keys() & b.keys()), "all_progress_both": len(matching),
                     "p2p_class_changed": sum(v for (left, right), v in matrix.items() if left != right),
                     "transition_matrix": {f"{left} -> {right}": n for (left, right), n in sorted(matrix.items())}}


def main(args):
    excludes, legacy = settings(args.website)
    directory = args.website / "data"
    assert (directory / "CURRENT_REV").read_text().strip() == "v1.0.2"
    latest, excluded, latest_funnel = parse(directory, excludes, legacy)
    old, older_excluded, old_funnel = parse(directory / "revisions/v1.0.1", excludes, legacy)
    write(args.output / "两类义务逐里程碑结果-12-07.csv", latest)
    write(args.output / "主分析排除记录-12-07.csv", excluded)
    repos = sorted({row["workspace"] for row in latest})
    write(args.output / "按仓库统计-12-07.csv",
          [{"workspace": repo, **summary([r for r in latest if r["workspace"] == repo])} for repo in repos])
    changes, matrix = paired(old, latest)
    write(args.output / "跨评分版本配对-12-07.csv", changes)
    scopes = {"main": summary(latest), "functional": summary([r for r in latest if r["functional"]]),
              "f2p_nonempty": summary([r for r in latest if r["f2p_required"]]),
              "official": summary([r for r in latest if r["official_agent"]]),
              "v1.0.1": summary(old), "scoring_pair": matrix,
              "v1.0.2_funnel": latest_funnel, "v1.0.1_funnel": old_funnel}
    (args.output / "两个版本分母与结果-12-07.json").write_text(json.dumps(scopes, indent=2) + "\n")
    print(json.dumps(scopes))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("website", type=Path)
    parser.add_argument("output", type=Path)
    main(parser.parse_args())
