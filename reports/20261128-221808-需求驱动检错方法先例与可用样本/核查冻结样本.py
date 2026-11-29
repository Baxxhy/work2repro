import argparse
import csv
import hashlib
import json
from collections import Counter
from pathlib import Path
from statistics import median


def lines(path):
    with path.open(encoding="utf-8") as stream:
        return [json.loads(line) for line in stream if line.strip()]


def write_table(path, rows):
    with path.open("w", newline="", encoding="utf-8") as stream:
        out = csv.DictWriter(stream, fieldnames=rows[0].keys(), delimiter="\t", lineterminator="\n")
        out.writeheader()
        out.writerows(rows)


def verified_source(repo, benchmark, record):
    key = record.get("artifact_id", record["instance_id"])
    directory = Path("results/test-generation-20261114", benchmark, "tasks", key, "generated")
    files = record["generated_files"]
    assert files
    for f in files:
        src = repo / directory / f["path"]
        assert hashlib.sha256(src.read_bytes()).hexdigest() == f["sha256"], src
    return str(directory), len(files)


def audit(repo, out):
    base = repo / "results/test-generation-20261114"
    fixed = base / "reports"
    data = Path("data/test-generation-20261114")
    artifacts = {(r["benchmark"], r["instance_id"]): r for r in json.loads((base / "task-artifacts.json").read_text())}
    tasks_file = data / "req2test-tasks.jsonl"
    requirements = {r["instance_id"]: i for i, r in enumerate(lines(repo / tasks_file), 1)}
    assert len(requirements) == 160
    with (fixed / "tsb-per-task.csv").open() as file:
        tsb = list(csv.DictReader(file))
    ready = []
    totals = Counter()
    for r in tsb:
        valid = float(r["validity_rate"])
        if valid < 0.8:
            continue
        task_id = r["instance_id"]
        spec = data / "testsuitebench-specifications" / task_id / "spec.md"
        assert (repo / spec).is_file()
        group = "高有效率且变异得分至多25%" if float(r["mutation_score"]) <= 0.25 else "高有效率且变异得分高于25%"
        gen, count = verified_source(repo, "testsuitebench", artifacts["testsuitebench", task_id])
        totals["tsb_verified_files"] += count
        ready.append(dict(benchmark="TestSuiteBench", task=task_id, group=group, requirement=str(spec),
                          jsonl_line="", frozen_source=gen, valid_rate=valid,
                          killed=int(r["n_mutants_killed"]), scored=int(r["n_mutants"])))
    for r in lines(fixed / "req2test-per-task.jsonl"):
        if not r["passed"] or r["exclusion"] is not None:
            continue
        assert r["mutation_status"] == "scored" and r["n_scored"] > 0
        assert r["kill_complete"] == (r["n_killed"] == r["n_scored"])
        task_id = r["instance_id"]
        gen, count = verified_source(repo, "req2test", artifacts["req2test", task_id])
        totals["r2t_verified_files"] += count
        group = "基准计分变异全检出" if r["kill_complete"] else "通过且漏检"
        ready.append(dict(benchmark="Req2Test", task=task_id, group=group, requirement=str(tasks_file),
                          jsonl_line=requirements[task_id], frozen_source=gen, valid_rate="",
                          killed=r["n_killed"], scored=r["n_scored"]))
    assert len({(r["benchmark"], r["task"]) for r in ready}) == len(ready)
    annotations = repo / "reports/pass-nonkill-20261116/FAILURE_MECHANISM_DATABASE.csv"
    with annotations.open() as stream:
        reviews = {r["instance_id"]: r for r in csv.DictReader(stream)}
    assert reviews.keys() == {r["task"] for r in ready if r["benchmark"] == "Req2Test" and r["group"] == "通过且漏检"}
    for r in ready:
        a = reviews.get(r["task"])
        r["prior_case_review"] = a["cause_group"] if a else "不在24条逐案归因范围"
        if a:
            assert int(a["n_killed"]) == r["killed"] and int(a["n_scored"]) == r["scored"]
    full = repo / "reports/20261120-161942-Req2Test最终结算"
    exclusions = json.loads((full / "summary.json").read_text())["population"]["excluded"]
    records = lines(full / "逐任务指标-11-20.jsonl")
    assert len({r["instance_id"] for r in records}) == len(records)
    eligible = [r for r in records if r["instance_id"] not in exclusions and r["exclusion"] is None]
    passed = [r for r in eligible if r["passed"]]
    assert all(r["mutation_status"] == "scored" and r["n_scored"] > 0 for r in passed)
    assert all(r["kill_complete"] == (r["n_killed"] == r["n_scored"]) for r in passed)
    misses = [dict(task=r["instance_id"], project=r["project"], killed=r["n_killed"], scored=r["n_scored"],
                   missed=r["n_scored"]-r["n_killed"]) for r in passed if r["n_killed"] < r["n_scored"]]
    summary = dict(tsb_projects=len(tsb), frozen_groups=dict(Counter(r["group"] for r in ready)),
                   reviewed_primary_attribution=dict(Counter(a["cause_group"] for a in reviews.values())),
                   reviewed_tasks_with_independent_gap=sum(a["requirement_gap_confirmed"] == "True" for a in reviews.values()),
                   verified_source_files=dict(totals), full_r2t_raw=len(records), full_r2t_eligible=len(eligible),
                   full_r2t_passed=len(passed), full_r2t_missed=len(misses),
                   full_r2t_missed_but_killed_some=sum(r["killed"] > 0 for r in misses),
                   full_r2t_missed_exactly_one=sum(r["missed"] == 1 for r in misses),
                   full_r2t_median_missed_given_miss=median(r["missed"] for r in misses),
                   full_r2t_missed_by_project=dict(sorted(Counter(r["project"] for r in misses).items())),
                   tsb_partial_among_low=sum(0 < r["killed"] < r["scored"] for r in ready
                                             if r["group"] == "高有效率且变异得分至多25%"))
    out.mkdir(parents=True, exist_ok=True)
    write_table(out / "首轮冻结样本-11-28.tsv", sorted(ready, key=lambda r: (r["benchmark"], r["task"])))
    write_table(out / "全量漏检任务-11-28.tsv", sorted(misses, key=lambda r: r["task"]))
    (out / "统计核验-11-28.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("repository", type=Path, help="Baxxhy/work2repro checkout")
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    audit(args.repository, args.output)
