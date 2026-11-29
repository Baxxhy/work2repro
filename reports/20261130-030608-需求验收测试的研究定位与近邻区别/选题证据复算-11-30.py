"""从 work2repro 的既有公开归档复算选题证据。只读实验结果。"""
import argparse
import csv
import json
from collections import Counter
from pathlib import Path
from statistics import mean


def load(path):
    return json.loads(path.read_text(encoding="utf-8"))


def collect(repo):
    reports = repo / "reports"
    audit = reports / "20261116-100400-全量复核与三项痛点"
    cases = reports / "20261124-165900-ISSTA需求测试选题"
    review = reports / "20261128-221808-需求驱动检错方法先例与可用样本"
    with (audit / "325条任务完整性与分析状态-11-16.csv").open() as stream:
        data = list(csv.DictReader(stream))
    with (audit / "八条业务缺口与主机制-11-16.csv").open() as stream:
        gaps = list(csv.DictReader(stream))
    passed = [r for r in data if r["benchmark"] == "req2test" and r["result"] == "pass" and not r["excluded"]]
    assert len({r["instance_id"] for r in gaps}) == 8
    assert {r["instance_id"] for r in gaps} <= {r["instance_id"] for r in passed}
    header = load(review / "页眉页脚四组实测-11-29.json")["observations"]
    word = load(cases / "原文档表格顺序核验结果-11-24.json")
    orders = word["replayed_orders"]
    word_task = next(row for row in gaps if row["instance_id"] == word["instance_id"])
    replay = load(cases / "已有断言反例结果-11-24.json")
    astgrep = next(r for r in replay["probes"] if r["instance_id"].startswith("ast-grep"))
    classification = Counter((r["allowed_by_spec_for_fixture"], r["frozen_assertion_accepts"]) for r in astgrep["observations"])
    req = load(reports / "20261120-161942-Req2Test最终结算/summary.json")["modes"]["leaderboard"]
    req_primary = {k: mean(v[k] for v in req["cells"].values()) for k in ("pass_at_1", "kill_complete_at_1")}
    cli = load(repo / "results/test-generation-20261114/reports/tsb-official-summary.json")["summaries"]
    cli_primary = {k: mean(r[k] for r in cli) for k in ("validity_rate", "mutation_score")}
    patches = reports / "20261129-223438-AI新功能需求验收的总问题与三个痛点/两个真实功能的逐补丁对照-11-29.tsv"
    with patches.open() as stream:
        django = [r for r in csv.DictReader(stream, delimiter="\t") if r["task"] == "django__django-14751"]
    basic = [r for r in django if r["basic_check_pass"] == "True"]
    assert (len(django), len(basic), len({r["patch_sha256"] for r in django})) == (9, 2, 9)
    return {
        "冻结的Req2Test": {"通过": len(passed), "确证有缺口": len(gaps), "分项目": dict(Counter(r["project"] for r in gaps)),
                         "主机制": dict(Counter(r["pain"] for r in gaps))},
        "24条漏检的既有主因归类": load(review / "统计核验-11-28.json")["reviewed_primary_attribution"],
        "页眉页脚对照": [[r["implementation"],r["fixture"],r["references_before"],r["passed"],r["total"]] for r in header],
        "Word顺序": {"官方杀死": int(word_task["n_killed"]), "计分变异": int(word_task["n_scored"]),
                   "错误排列":sum(not r["allowed"] for r in orders),
                   "接受错误排列":sum(not r["allowed"] and r["frozen_assertion_accepts"] for r in orders)},
        "ast-grep结果重放": {"合法且接受":classification[True,True], "合法遭拒":classification[True,False],
                          "违规被接受":classification[False,True], "违规被拒":classification[False,False]},
        "Django定向案例": {"不同补丁":len(django), "普通迁移通过":len(basic),
                       "上组中合并迁移失败":sum(int(r["workflow_checks_failed"]) > 0 for r in basic)},
        "Req2Test_11月20日八项目官方主指标":req_primary,
        "TestSuiteBench_165应用官方主指标":cli_primary,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("repo",type=Path,help="work2repro 仓库")
    args = parser.parse_args()
    print(json.dumps(collect(args.repo), ensure_ascii=False, indent=2))
