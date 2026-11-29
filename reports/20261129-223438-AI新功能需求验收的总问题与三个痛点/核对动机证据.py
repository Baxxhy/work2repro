"""从既有逐项记录复核动机中的分母，不执行生成代码。"""
import argparse
import csv
import hashlib
import json
from collections import Counter
from pathlib import Path


CASES = {
    "scikit-learn__scikit-learn-26786": (
        "sklearn/tests/test_base.py::test_clone_dict",
        ["sklearn/model_selection/tests/test_search.py::test_search_estimator_param[" + p + "]"
         for p in ("GridSearchCV-param_grid", "HalvingGridSearchCV-param_grid",
                   "RandomizedSearchCV-param_distributions")]),
    "django__django-14751": (
        "test_makemigrations_scriptable (migrations.test_commands.MakeMigrationsTests)",
        ["test_makemigrations_scriptable_merge (migrations.test_commands.MakeMigrationsTests)"]),
}


def records(path):
    with path.open(encoding="utf-8") as stream:
        return [json.loads(line) for line in stream if line.strip()]


def case_results(submissions):
    details = {}
    observed = {key: 0 for key in CASES}
    for run in sorted(submissions.glob("*/evaluation_details.jsonl")):
        for row in records(run):
            task = row["instance_id"]
            if task not in CASES:
                continue
            observed[task] += 1
            patch = row.get("model_patch")
            if not patch or not patch.strip() or row.get("applied") is not True:
                continue
            basic, workflows = CASES[task]
            successes, failures = set(row["F2P"]["success"]), set(row["F2P"]["failure"])
            assert not successes & failures
            assert {basic, *workflows} <= successes | failures
            digest = hashlib.sha256(patch.encode("utf-8")).hexdigest()
            values = (basic in successes, sum(n in failures for n in workflows), bool(row["resolved"]))
            key = task, digest
            if key in details:
                assert details[key] == values
            details[key] = values
    counts = {}
    rows = []
    for task, (_, workflows) in CASES.items():
        group = [v for (name, _), v in details.items() if name == task]
        assert observed[task] == 15
        counts[task] = dict(submission_rows=observed[task], applied_unique=len(group),
                            basic_pass=sum(a for a, _, _ in group),
                            basic_pass_but_fails_a_workflow=sum(a and b > 0 for a, b, _ in group),
                            basic_pass_but_fails_all_workflows=sum(a and b == len(workflows) for a, b, _ in group),
                            number_of_workflows=len(workflows), officially_resolved=sum(c for _, _, c in group))
    for (task, digest), (basic, failed, resolved) in sorted(details.items()):
        rows.append(dict(task=task, patch_sha256=digest, basic_check_pass=basic,
                         workflow_checks_failed=failed, workflow_checks_total=len(CASES[task][1]),
                         officially_resolved=resolved))
    return counts, rows


def fixed_requirement_evidence(repo):
    results = repo / "results/test-generation-20261114/reports"
    excluded = json.loads((results / "req2test-official-summary.json").read_text())["population"]["excluded"]
    raw = records(results / "req2test-per-task.jsonl")
    eligible = [row for row in raw if row["instance_id"] not in excluded and row["exclusion"] is None]
    passed = {row["instance_id"]: row for row in eligible if row["passed"]}
    complete = {task for task, row in passed.items() if row["kill_complete"] is True}
    remaining = passed.keys() - complete

    opinions = repo / "reports/20261116-100400-全量复核与三项痛点/八条业务缺口与主机制-11-16.csv"
    with opinions.open(encoding="utf-8") as stream:
        gaps = {row["instance_id"]: row for row in csv.DictReader(stream)}
    assert gaps.keys() <= passed.keys()
    for task, row in gaps.items():
        assert int(row["n_killed"]) == passed[task]["n_killed"]
        assert int(row["n_scored"]) == passed[task]["n_scored"]
        assert (row["group"] == "KillComplete") == (task in complete)

    reasons_file = repo / "reports/pass-nonkill-20261116/FAILURE_MECHANISM_DATABASE.csv"
    with reasons_file.open(encoding="utf-8") as stream:
        reasons = {row["instance_id"]: row for row in csv.DictReader(stream)}
    assert reasons.keys() == remaining
    for task, row in reasons.items():
        assert (int(row["n_killed"]), int(row["n_scored"])) == (passed[task]["n_killed"], passed[task]["n_scored"])
    return dict(raw_tasks=len(raw), eligible_tasks=len(eligible), passed=len(passed),
                graded_complete=len(complete), graded_incomplete=len(remaining),
                reviewed_gap_among_complete=sorted(complete & gaps.keys()),
                reviewed_gap_among_incomplete=sorted(remaining & gaps.keys()),
                recorded_gap_projects=dict(sorted(Counter(row["project"] for row in gaps.values()).items())),
                incomplete_primary_cause=dict(Counter(row["cause_group"] for row in reasons.values())))


def reproduce(repo):
    full = repo / "reports/20261120-161942-Req2Test最终结算"
    exclude = json.loads((full / "summary.json").read_text())["population"]["excluded"]
    raw = records(full / "逐任务指标-11-20.jsonl")
    valid = [r for r in raw if r["instance_id"] not in exclude and r["exclusion"] is None]
    passed = [r for r in valid if r["passed"]]
    per_project = {}
    for project in sorted({r["project"] for r in passed}):
        group = [r for r in passed if r["project"] == project]
        assert all(r["mutation_status"] == "scored" and r["n_scored"] > 0 for r in group)
        per_project[project] = dict(passed=len(group),
                                    passed_with_any_miss=sum(r["n_killed"] < r["n_scored"] for r in group),
                                    mutant_pairs_scored=sum(r["n_scored"] for r in group),
                                    mutant_pairs_missed=sum(r["n_scored"] - r["n_killed"] for r in group))
    overall = {k: sum(r[k] for r in per_project.values()) for k in next(iter(per_project.values()))}
    overall.update(raw_tasks=len(raw), eligible_tasks=len(valid))
    with (repo / "results/test-generation-20261114/reports/tsb-per-task.csv").open() as stream:
        tsb = list(csv.DictReader(stream))
    high = [r for r in tsb if float(r["validity_rate"]) >= .80]
    ts = dict(projects=len(tsb), high_validity=len(high),
              high_validity_low_mutation=sum(float(r["mutation_score"]) <= .25 for r in high))
    root = repo / "reports/20261124-165900-ISSTA需求测试选题"
    order = json.loads((root / "逐任务复算结果-11-24.json").read_text())["public_text_order_screen"]
    obs = json.loads((root / "已有断言反例结果-11-24.json").read_text())["probes"][0]["observations"]
    probe = Counter(("legal" if o["allowed_by_spec_for_fixture"] else "illegal",
                     "accepted" if o["frozen_assertion_accepts"] else "rejected") for o in obs)
    ts.update(specs_explicitly_allow_output_reordering=order["labels"]["output"],
              ast_grep_probe={f"{v}_{s}":n for (v,s),n in probe.items()})
    return dict(req2test_overall=overall, req2test_by_project=per_project, testsuitebench=ts)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("repository", type=Path)
    p.add_argument("submissions", type=Path)
    p.add_argument("output", type=Path)
    args = p.parse_args()
    out = args.output
    out.mkdir(parents=True, exist_ok=True)
    counts, rows = case_results(args.submissions)
    summary = reproduce(args.repository)
    summary["fixed_req2test_requirement_evidence"] = fixed_requirement_evidence(args.repository)
    summary["public_feature_cases"] = counts
    (out / "动机统计核对-11-29.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2)+"\n")
    with (out / "两个真实功能的逐补丁对照-11-29.tsv").open("w", encoding="utf-8", newline="") as f:
        wr = csv.DictWriter(f, delimiter="\t", fieldnames=rows[0], lineterminator="\n")
        wr.writeheader()
        wr.writerows(rows)
