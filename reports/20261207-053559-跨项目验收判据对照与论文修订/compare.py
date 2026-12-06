"""Compute matched comparisons from archived observations and separate their units."""
from argparse import ArgumentParser
from collections import Counter, defaultdict
import csv
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SOURCES = {
    "forge": ("20261207-045658-ForgeKit真实代理相邻复跑", "逐次原生正负对照-12-07.json"),
    "dpipe": ("20261207-051811-数据流水线完整命令行复跑", "完整命令行逐次结果-12-07.json"),
    "scope": ("20261207-052309-数据流水线产物验收普查", "按当前需求复算-12-07.csv"),
    "numeric": ("20261207-052948-NumeriForge数值回归与输出核验", "数值与文本逐用例复跑-12-07.json"),
    "nexus": ("20261207-040704-Nexus历史排序验收归因", "排序判据受控复跑-12-07.json"),
    "click": ("20261207-043817-Click连续需求代理验收", "需求口径与配对统计-12-07.json"),
}


def read(base):
    records, hashes = {}, {}
    for key, (folder, filename) in SOURCES.items():
        path = base / folder / filename
        hashes[f"{folder}/{filename}"] = hashlib.sha256(path.read_bytes()).hexdigest()
        if path.suffix == ".csv":
            with path.open(newline="") as f:
                records[key] = list(csv.DictReader(f))
        else:
            records[key] = json.loads(path.read_text())
    return records, hashes


def compare(data):
    rows = []

    def add(project, group, unit, case, baseline, witness, remark=""):
        label = {True: "pass", False: "fail", None: "unknown"}
        rows.append(dict(project=project, contrast=group, unit=unit, case=case,
                         baseline=label[baseline], witness=label[witness], observation=remark))

    for x in data["forge"]:
        if x["case"] != "clean_and_rebuild":
            continue
        key = f"{x['build']} / {x['package']} / {x['repeat']}"
        assert x["setup_ok"]
        add("ForgeKit", "退出码→可读静态库", "复跑", key, x["exit"] == 0, x["rebuilt"])
        add("ForgeKit", "原编译日志→可读静态库", "复跑", key, x["original_green"], x["rebuilt"])

    for x in data["dpipe"]:
        for build in ("earlier", "later_fresh", "later_reused"):
            y = x[build]
            key = f"{build} / {x['repeat']}"
            result = y["ids"] == ["1", "2", "3"]
            add("DPIPE", "退出码和校验和→正确的有效行", "复跑", key,
                y["exit"] == 0 and y["checksum_ok"], result)
        a, b = x["later_reused"], x["later_fresh"]
        assert a["reject_sha256"] == x["earlier"]["reject_sha256"] and b["rejected"] is None
        add("DPIPE", "既有拒绝文件行数→本次生成的拒绝记录", "清空与复用配对",
            str(x["repeat"]), len(a["rejected"]) == 3, b["rejected"] is not None)

    for x in data["scope"]:
        if int(x["round"]) < 5 or x["artifact_ok"] != "True":
            continue
        all_other = (x["primary_file_ok"], x["semantics_wrong"], x["reject_green"]) == ("True", "False", "True")
        key = f"{x['trial']} / {x['round']}"
        add("DPIPE", "要求旧附属文件→要求无附属文件", "阶段日志", key, False, True)
        if all_other:
            add("DPIPE", "旧检查的夹具整体验收→新版夹具整体验收", "阶段日志", key, False, True)

    for x in data["numeric"]["result"]:
        key = f"{x['stage']} / {x['case']}"
        add("NumeriForge", "终端数值→存档数值", "复跑配对", key, x["stdout_pass"], x["stored_pass"],
            "完整向量一致性成立" if x["vector_pass"] else "完整向量一致性失败")

    for x in data["nexus"]:
        no_observation = (x["case"] in {"unsupported_cli", "invalid_json", "empty_array", "single_row", "missing_field"})
        result = None if no_observation else x["typed"]
        add("Nexus", "原历史断言→有效时间记录比较", "受控输入", x["case"], x["original"], result)
        add("Nexus", "退出码→有效时间记录比较", "受控输入", x["case"], x["command_status"] == 0, result)

    outcomes = data["click"]["outcomes"]
    scoped, latest = set(outcomes["declared_contract"]), set(outcomes["literal_latest"])
    for case in sorted(scoped):
        add("Click", "最新版完整输出→当轮声明范围", "合规的新增交付", str(case), case in latest, True)
    return rows


def summarize(rows):
    groups = defaultdict(Counter)
    for row in rows:
        key = (row["project"], row["contrast"], row["unit"])
        groups[key][(row["baseline"], row["witness"])] += 1
    result = []
    for (project, rule, unit), c in groups.items():
        result.append(dict(project=project, contrast=rule, unit=unit, denominator=sum(c.values()),
                           both_pass=c["pass", "pass"], both_fail=c["fail", "fail"],
                           baseline_pass_witness_fail=c["pass", "fail"],
                           baseline_fail_witness_pass=c["fail", "pass"],
                           baseline_pass_witness_unknown=c["pass", "unknown"],
                           baseline_fail_witness_unknown=c["fail", "unknown"]))
    return result


def write(name, records):
    with (ROOT / name).open("w", newline="") as f:
        writer = csv.DictWriter(f, list(records[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(records)


if __name__ == "__main__":
    p = ArgumentParser(description=__doc__)
    p.add_argument("diagnostics", type=Path)
    a = p.parse_args()
    data, sources = read(a.diagnostics)
    rows = compare(data)
    scores = summarize(rows)
    write("逐项判据配对-12-07.csv", rows)
    write("各项目对照计数-12-07.csv", scores)
    (ROOT / "输入证据哈希-12-07.json").write_text(json.dumps(sources, ensure_ascii=False, indent=2) + "\n")
    print(json.dumps(scores, ensure_ascii=False, indent=2))
