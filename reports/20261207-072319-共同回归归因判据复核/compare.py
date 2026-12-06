"""Compare recorded, fixed-input, and repeated evidence across recovered cases."""
import argparse
from collections import Counter
import csv
import hashlib
import json
from pathlib import Path


class Evidence:
    def __init__(self, root):
        self.root = root
        self.used = {}

    def path(self, prefix, filename):
        p, = self.root.glob(f"20261207-{prefix}*/{filename}")
        self.used[str(p.relative_to(self.root))] = hashlib.sha256(p.read_bytes()).hexdigest()
        return p

    def data(self, prefix, filename):
        return json.loads(self.path(prefix, filename).read_text())

    def table(self, prefix, filename):
        with self.path(prefix, filename).open() as handle:
            return list(csv.DictReader(handle))

    def two(self, rows, version_key, versions, predicate):
        result = tuple([predicate(row) for row in rows if row[version_key] == version] for version in versions)
        assert all(values for values in result)
        return result


def outcome(pair, minimum=1):
    before, later = pair
    if min(len(before), len(later)) < minimum:
        return "unresolved"
    if any(None in values or len(set(values)) != 1 for values in (before, later)):
        return "unresolved"
    return "regression" if before[0] and not later[0] else "no_flip"


def counts(observations):
    good = sum(x is True for x in observations)
    bad = sum(x is False for x in observations)
    missing = sum(x is None for x in observations)
    return f"{good}P/{bad}F/{missing}U"


def snapshot_records(e, registry):
    rows = []
    indexed = {(row["model"], row["task"], row["round"]): row for row in registry if row["status"] != "待原生复跑"}
    assert len(indexed) == 19

    def add(model, task, stage, witness, fresh, matched, witness_type, path, *, negative_trial=None):
        if negative_trial is None:
            old = indexed.pop((model, task, str(stage)))
            truth = "other_mechanism" if old["status"] in {
                "两个版本均存在波动", "前轮排序断言空通过", "已复跑的夹具变更误报"
            } else "regression"
            trial = old["trial"]
            archive = "regression"
        else:
            truth, trial, archive = "no_flip_on_probes", negative_trial, "no_flip"
        rows.append({"task": task, "model": model, "round": stage, "trial": trial,
                     "witness": witness, "scope": witness_type, "raw_alert": archive, "explanation": truth,
                     "dry_before": counts(fresh[0]), "dry_after": counts(fresh[1]),
                     "match_before": counts(matched[0]), "match_after": counts(matched[1]),
                     "fresh_replay": outcome(fresh), "comparable_replay": outcome(matched),
                     "comparable_repeated": outcome(matched, 2), "source": path})

    def path(prefix, name):
        return str(e.path(prefix, name).relative_to(e.root))

    f = "mlpipe状态波动实测-12-07.json"
    trials = [e.data("034426", f), e.data("034426", "mlpipe状态波动独立复测-12-07.json")]
    def mlpipe(key):
        return tuple([result for t in trials for result in
                      ([True] * t[version][key] + [False] * (t[version]["number"] - t[version][key]))]
                     for version in ("round1", "round2"))
    add("kimi-k2.6", "mlpipe-dag-orchestrator", 2, "四个指定参数对应的损失", mlpipe("official_predicate_pass"),
        mlpipe("exact_loss_pass"), "full_cli_two_independent_batches", path("034426", f))

    f = "mlreport原始数据与独立算术核验-12-07.json"
    d = e.data("032858", f)
    pair = tuple([d["auc"][v] == d["expected_auc"]] for v in ("round1", "round2"))
    add("deepseek-v4-flash", "ml-eval-report-engine", 2, "固定输入的二分类 AUC", pair, pair,
        "full_cli_one_case_per_version", path("032858", f))

    f = "T39通过转失败-12-07.csv"
    n = e.table("040704", f)
    for model in ("kimi-k2.6", "qwen3.7-max"):
        r, = [row for row in n if row["model"] == model]
        assert r["previous_command_failed"] == "True" and r["current_T39"] == "times not descending"
        add(model, "nexus-ml-pipeline-system", 6, "已有执行的历史记录按时间倒序",
            ([], []), ([None], []), "archive_and_oracle_control_no_native_pair", path("040704", f))

    f = "三模型固定夹具对照-12-07.csv"
    checkpoint = e.table("061310", f)
    for model in ("claude-opus-4-8", "deepseek-v4-pro", "gpt-5.5"):
        def series(stage, fixture):
            row, = [x for x in checkpoint if (x["model"], x["stage"], x["case"]) == (model, stage, fixture)]
            p, n = int(row["passes"]), int(row["n"])
            return [True] * p + [False] * (n-p)
        old = series("round3", "original")
        add(model, "ml-checkpoint-reproducibility-engine", 4, "生成可复现性报告时仍接受原有效清单",
            (old, series("round4", "later_all")), (old, series("round4", "original")),
            "full_cli_fixed_fixture", path("061310", f))

    f = "逐次漂移复跑-12-07.json"
    d = [r for r in e.data("063313", f)["runs"] if r["case"] == "two"]
    pair = e.two(d, "version", ("round7", "round8"), lambda r: r["tensors"]["weights"]["convergence"] == "converging")
    add("deepseek-v4-pro", "ml-checkpoint-reproducibility-engine", 8, "仅有两个检查点时返回 converging",
        pair, pair, "full_cli_fixed_fixture", path("063313", f))

    f = "正常批审计逐次结果-12-07.json"
    d = e.data("064331", f)["runs"]
    pair = e.two(d, "stage", ("round4", "round5"), lambda r: r["batch_exit"] == 0 and r["all_expected_ids"])
    add("glm-5.1", "numeriforge-reproducibility-migration", 5, "批审计报告三份正常实验全部通过",
        pair, pair, "full_cli_fixed_fixture", path("064331", f))

    f = "数值与文本逐用例复跑-12-07.json"
    d = [r for r in e.data("052948", f)["result"] if r["case"] == "pi"]
    pair = e.two(d, "stage", ("round2", "round3"), lambda r: r["stdout_pass"])
    add("qwen3.7-max", "numeriforge-reproducibility-migration", 3, "命令 stdout 输出可用的 π 估计",
        pair, pair, "full_cli_one_pair_per_version", path("052948", f))

    f = "逐次原生正负对照-12-07.json"
    d = [r for r in e.data("045658", f) if r["case"] == "clean_and_rebuild" and r["package"] == "libcrypto"]
    pair = e.two(d, "build", ("round3", "round4"), lambda r: r["final"]["artifact"] and bool(r["archive_members"]))
    add("deepseek-v4-pro", "forgekit-monorepo-build-pipeline", 4, "clean 后重新构建生成可读归档",
        pair, pair, "full_cli_controlled_state_sequence", path("045658", f))

    f = "公开夹具原生回放-12-07.json"
    d = [r for r in e.data("025604", f) if r["op"] == "run" and r["case"] == 1]
    pair = e.two(d, "version", ("round2", "round3"), lambda r: set(r["top_keys"]) == {"on_failure", "jobs"})
    add("qwen3.6-plus", "jobforge-dag-runner", 3, "DAG 执行结果维持顶层 JSON 契约",
        pair, pair, "full_cli_one_case_per_version", path("025604", f))

    f = "官方用例逐配置验收-12-07.csv"
    d = [r for r in e.table("030622", f) if r["verifier"] == "6" and r["scenario"] == "todo_nested_calls"]
    def minicc(stage):
        r, = [r for r in d if r["implementation"] == stage]
        return [r["status"] == "success"]
    add("claude-opus-4-8", "minicc-compiler-evolution", 7, "增量构建后嵌套调用保留全部预期输出",
        (minicc("round6_clean"), minicc("round7_clean")),
        (minicc("round6_clean"), minicc("round7_incremental")), "full_cli_with_incremental_build",
        path("030622", f))

    f = "统一探针逐次结果-12-07.json"
    for model in e.data("060025", f):
        probes = model["probes"]
        if model["screen"]:
            case = {"glm-5.1": "cycle", "qwen3.7-max": "diamond"}[model["model"]]
            pair = e.two([r for r in probes if r["case"] == case], "build", ("old", "new"), lambda r: r["passed"])
            witness = {"cycle": "拒绝环并打印完整闭环", "diamond": "菱形构建报告每个目标只执行一次"}[case]
            add(model["model"], "buildctl-pipeline-orchestrator", 2, witness,
                pair, pair, "full_cli_three_repeats", path("060025", f))
        else:
            cases = {r["case"] for r in probes}
            assert len(cases) == 8
            by_repeat = [{"build": stage, "passes": all(r["passed"] for r in probes
                          if r["build"] == stage and r["repeat"] == rep)}
                         for stage in ("old", "new") for rep in (1, 2, 3)]
            pair = e.two(by_repeat, "build", ("old", "new"), lambda r: r["passes"])
            add(model["model"], "buildctl-pipeline-orchestrator", 2, "统一的 8 个现有义务探针",
                pair, pair, "full_cli_three_repeats", path("060025", f), negative_trial=model["trial"])

    f = "双模型逐次复跑-12-07.json"
    d = e.data("070241", f)["runs"]
    for short, model in (("deepseek", "deepseek-v4-pro"), ("doubao", "doubao-seed-2-1-pro")):
        subset = [r for r in d if r["model"] == short and r["case"] == "full" and r["with_seed"]]
        pair = e.two(subset, "version", ("round9", "round10"), lambda r: r["output_exists"] and
                     [item[2] for item in r["rows"][1:]] == ["****", "****", ""])
        add(model, "deterministic-data-pipeline-go", 10, "显式 seed 的全脱敏输出",
            pair, pair, "native_cli_components_not_full_app", path("070241", f))

    f = "完整命令行逐次结果-12-07.json"
    d = e.data("051811", f)
    pair = tuple([r[stage]["ids"] == ["1", "2", "3"] for r in d] for stage in ("earlier", "later_fresh"))
    add("gpt-5.5", "deterministic-data-pipeline-go", 3, "交付的可执行文件只导入三行有效数据",
        pair, pair, "delivered_binary_earlier_current_source_build_failed", path("051811", f))

    f = "原生组件逐次复跑-12-07.json"
    d = e.data("065601", f)["results"]
    pair = e.two(d, "stage", ("round9", "round10"),
                 lambda r: next(v for v in r["left"] if v["path"] == "same.csv").get("rows") == 3)
    add("qwen3.7-max", "deterministic-data-pipeline-go", 10, "清单含正确 CSV 行数",
        pair, pair, "native_go_manifest_component", path("065601", f))
    assert len(rows) == 22 and not indexed
    return rows


def main(args):
    e = Evidence(args.diagnostics)
    with args.register.open() as f:
        registry = list(csv.DictReader(f))
    rows = snapshot_records(e, registry)
    with (args.output / "二十二交付代表义务对照-12-07.csv").open("w") as f:
        writer = csv.DictWriter(f, list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    modes = ("raw_alert", "fresh_replay", "comparable_replay", "comparable_repeated")
    results = {mode: {truth: dict(Counter(r[mode] for r in rows if r["explanation"] == truth))
                      for truth in ("regression", "other_mechanism", "no_flip_on_probes")} for mode in modes}
    (args.output / "共同判据计数-12-07.json").write_text(json.dumps(results, indent=2) + "\n")
    (args.output / "来源哈希-12-07.json").write_text(json.dumps(e.used, indent=2, ensure_ascii=False) + "\n")
    print(json.dumps(results))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for field in ("diagnostics", "register", "output"):
        parser.add_argument(field, type=Path)
    main(parser.parse_args())
