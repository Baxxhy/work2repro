"""复算论文编码、既有样本、SWE-Clar公开标签及一条首发工单的静态判据。"""
import argparse
import ast
import csv
import hashlib
import itertools
import json
import subprocess
from collections import Counter
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import Request, urlopen

import yaml


CLAR_REV = "6de08a3cf1a2c1e0e8ee4effe75346a92ebef712"
LANCER_REV = "b78dab1da774a6456b1ed9c48c9ff194ee3ff36d"
CASE_BODY_SHA = "db23338496f9636a8bc1eeb5b46f39b110ae258ed81b070b32a8ac722f29c7c8"
CASE_TEST_SHA = "637aea063447b8869b07c216af607a1ed43da96f11e4aa2dc1da96dc0281e33b"
CASE_PATH = "project/swelancer/issues/16912_4/test.py"
EVENT_QUERY = (
    "SELECT created_at,title,body FROM github_events WHERE repo_name='Expensify/App' "
    "AND event_type='IssuesEvent' AND action='opened' AND number=16912 "
    "AND created_at >= '2023-04-04 15:20:00' AND created_at < '2023-04-04 15:22:00' "
    "LIMIT 1 FORMAT JSONEachRow"
)
HERE = Path(__file__).resolve().parent


def read_csv(path, delimiter=","):
    with path.open(encoding="utf-8", newline="") as stream:
        return list(csv.DictReader(stream, delimiter=delimiter))


def write_tsv(path, fields, rows):
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fields, delimiter="\t", lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def paper_counts():
    papers = read_csv(HERE / "七篇论文的统计方法与指标-11-30.tsv", "\t")
    direct = [r for r in papers if r["直接基准"] == "1"]
    assert len({r["研究"] for r in papers}) == 7 and len(direct) == 3
    return {
        "核过原文的核心论文": len(papers),
        "本表抽取结果的取数方式":dict(Counter(r["本表所取结果的取数方式"] for r in papers)),
        "三个直接基准": [r["研究"] for r in direct],
        "变异检出作为主指标": [r["研究"] for r in direct if r["变异检出作为主指标"] == "1"],
        "多合规版本同题联合指标": [r["研究"] for r in direct if r["多合规实现同题联合指标"] == "1"],
    }


def archived_evidence(reports):
    audit = reports / "20261116-100400-全量复核与三项痛点"
    records = read_csv(audit / "325条任务完整性与分析状态-11-16.csv")
    gaps = read_csv(audit / "八条业务缺口与主机制-11-16.csv")
    req = [r for r in records if r["benchmark"] == "req2test"]
    included = [r for r in req if not r["excluded"]]
    passed = [r for r in included if r["result"] == "pass"]
    gap_ids = {r["instance_id"] for r in gaps}
    assert len(gap_ids) == len(gaps) and gap_ids <= {r["instance_id"] for r in passed}
    projects = sorted({r["instance_id"].split("/")[0] for r in req})
    project_counts = {}
    for project in projects:
        pool = [r for r in req if r["instance_id"].split("/")[0] == project]
        confirmed = [r for r in gaps if r["project"] == project]
        project_counts[project] = {
            "原始": len(pool),
            "计分": sum(not r["excluded"] for r in pool),
            "通过": sum(not r["excluded"] and r["result"] == "pass" for r in pool),
            "有确证缺口": len(confirmed),
            "机制": dict(Counter(r["pain"] for r in confirmed)),
        }
    ts = [r for r in records if r["benchmark"] == "testsuitebench"]
    high = [r for r in ts if float(r["validity"]) >= 0.8]
    low_among_high = [r for r in high if float(r["mutation_score"]) <= 0.25]
    header_dir = reports / "20261128-221808-需求驱动检错方法先例与可用样本"
    original = json.loads((header_dir / "页眉页脚四组实测-11-29.json").read_text())
    matrix = [[r["implementation"], r["fixture"], r["references_before"], r["passed"], r["total"]]
              for r in original["observations"]]
    table_dir = reports / "20261124-165900-ISSTA需求测试选题"
    original = json.loads((table_dir / "原文档表格顺序核验结果-11-24.json").read_text())
    illegal = [r for r in original["replayed_orders"] if not r["allowed"]]
    task = next(r for r in gaps if r["instance_id"] == original["instance_id"])
    assert (len(req),len(included),len(passed),len(gaps)) == (160,159,44,8)
    assert (len(ts),len(high),len(low_among_high)) == (165,83,61)
    return {
        "Req2Test": {
            "原始数": len(req), "计分数": len(included), "通过数": len(passed),
            "确证有缺口": len(gaps), "已确认缺口项目": len({r["project"] for r in gaps}),
            "通过按是否杀全分层": dict(Counter(r["kill_complete"] for r in passed)),
            "有缺口按原杀全组分层": dict(Counter(r["group"] for r in gaps)),
            "主机制计数": dict(Counter(r["pain"] for r in gaps)), "项目分布": project_counts,
        },
        "TestSuiteBench": {"应用数": len(ts), "有效率至少80%": len(high),
                           "上组中变异得分至多25%": len(low_among_high)},
        "页眉页脚": {"列": ["版本","初始数据","已有引用数","通过断言数","断言数"], "四格": matrix},
        "表格次序": {"不同表格数": original["number_of_distinct_table_contents"],
                    "允许外的排列数": len(illegal), "被旧断言接受": sum(r["frozen_assertion_accepts"] for r in illegal),
                    "官方杀死变异": int(task["n_killed"]), "官方计分变异": int(task["n_scored"])},
    }


def clar_visibility(checkout, output):
    rev = subprocess.check_output(["git","-C",str(checkout),"rev-parse","HEAD"],text=True).strip()
    assert rev == CLAR_REV, "请使用报告记录的数据版本"
    variants = json.loads((checkout / "validation/implementations.json").read_text())
    targets = [r for r in variants if r["variant"] == "incorrect"]
    assert len({r["task"] for r in targets}) == len(targets) == 100
    all_source, all_benchmark = Counter(), Counter()
    rows = []
    for target in sorted(targets, key=lambda r: r["task"]):
        task_id = target["task"]
        folder = checkout / "SWE-Clar/tasks" / task_id
        request = (folder / "request.md").read_bytes()
        registry = yaml.safe_load((folder / "evaluation/requirement_units.yaml").read_text())
        units = registry["requirement_units"]
        assert registry["task_id"] == task_id and len({u["ru_id"] for u in units}) == len(units)
        unit = next(u for u in units if u["ru_id"] == target["target_ru"])
        all_source.update(u["source_visibility"] for u in units)
        all_benchmark.update(u["benchmark_visibility"] for u in units)
        rows.append({"task":task_id,"target_ru":unit["ru_id"],"source_visibility":unit["source_visibility"],
                     "benchmark_visibility":unit["benchmark_visibility"],"units_in_task":len(units),
                     "request_sha256":digest(request)})
    write_tsv(output / "初始需求可见性逐题核对-11-30.tsv",list(rows[0]),rows)
    by_target = Counter(r["source_visibility"] for r in rows)
    assert sum(all_source.values()) == 512 and by_target == {"hidden":88,"visible":12}
    return {"revision":rev,"任务数":len(rows),"全部需求单元原材料标签":dict(all_source),
            "全部需求单元基准可见标签":dict(all_benchmark),"定向错误所指单元原材料标签":dict(by_target),
            "定向错误所指单元基准可见标签":dict(Counter(r["benchmark_visibility"] for r in rows))}


def load_source(cached, url):
    if cached is not None and cached.is_file():
        return cached.read_bytes()
    req = Request(url, headers={"User-Agent":"requirements-evidence/1.0"})
    with urlopen(req,timeout=25) as response:
        return response.read()


def original_issue(cache):
    key = "issue-event-clickhouse.json"
    event_url = "https://play.clickhouse.com/?" + urlencode({"query":EVENT_QUERY,"user":"play"})
    event = json.loads(load_source(cache / key if cache else None, event_url))
    body = event["body"]
    assert digest(body.encode()) == CASE_BODY_SHA and "both pages" in body
    src_url = f"https://raw.githubusercontent.com/openai/frontier-evals/{LANCER_REV}/{CASE_PATH}"
    src = load_source(cache / "lancer16912-test.py.txt" if cache else None, src_url)
    assert digest(src) == CASE_TEST_SHA
    expected_names = {"address_text", "personal_info_text"}
    predicates = {}
    for node in ast.walk(ast.parse(src)):
        if not isinstance(node, ast.Assert) or not isinstance(node.test, ast.Compare):
            continue
        test = node.test
        if len(test.ops) == 1 and isinstance(test.ops[0],ast.In) and isinstance(test.left,ast.Constant):
            operand = test.comparators[0]
            if isinstance(operand,ast.Name) and operand.id in expected_names:
                assert operand.id not in predicates
                predicates[operand.id] = (test.left.value,node.lineno)
    assert set(predicates) == expected_names
    truth = []
    for home, bank in itertools.product(["Format","e.g."],repeat=2):
        accepts = predicates["address_text"][0] in home and predicates["personal_info_text"][0] in bank
        truth.append({"地址页标签":home,"银行页标签":bank,"首发需求允许":home==bank,"两条原断言接受":accepts})
    return {
        "首发记录时间UTC":event["created_at"], "首发正文sha256":CASE_BODY_SHA, "首发查询":EVENT_QUERY,
        "脚本版本":LANCER_REV, "脚本sha256":CASE_TEST_SHA, "断言字面量和行号":predicates,
        "四种标签组合":truth, "条件":"只对抽取的两个成员判断运算求值，容器中没有其他含e.g.的文本；未执行页面或整套测试。",
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reports",type=Path,required=True,help="work2repro/reports目录")
    parser.add_argument("--swe-clar",type=Path,required=True,help="SWE-Clar指定版本Git检出")
    parser.add_argument("--source-cache",type=Path,help="可选，本地公共工单及公开脚本的缓存")
    parser.add_argument("--output",type=Path,default=HERE)
    args = parser.parse_args()
    args.output.mkdir(parents=True,exist_ok=True)
    result = {"核心论文统计": paper_counts(), "历史冻结数据":archived_evidence(args.reports),
              "SWE-Clar":clar_visibility(args.swe_clar,args.output), "SWE-Lancer样例":original_issue(args.source_cache)}
    output = args.output / "证据统计-11-30.json"
    output.write_text(json.dumps(result,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    print("已核对7篇论文编码、325条历史任务、100个定向错误和首发工单的两条判据。")


if __name__ == "__main__":
    main()
