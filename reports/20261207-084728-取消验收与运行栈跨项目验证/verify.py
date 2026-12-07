"""Verify the published cancellation records without rebuilding Ninja."""
from collections import Counter
import hashlib
from itertools import product
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
CASES = {"complete": None, "dry_run": None, "interrupt_int": "SIGINT", "interrupt_term": "SIGTERM"}


def read(name):
    return json.loads((ROOT / name).read_text())


def check_fixture(row, exit_code):
    case = row["case"]
    assert row["started"] == (case != "dry_run")
    assert row["artifact"] == ("keep this artifact\n" if case == "complete" else None)
    assert row["signal_sent"] == CASES[case]
    assert row["exit"] == exit_code
    assert row["message"] == (exit_code == 130)
    if "signal_seen" in row:
        assert row["signal_seen"] == ([CASES[case]] if CASES[case] else [])


def check_design(rows, fields, levels):
    actual = Counter(tuple(row[field] for field in fields) for row in rows)
    assert actual == Counter(product(*levels))


def verify():
    for manifest in [*ROOT.glob("*冻结-12-07.sha256"), *ROOT.glob("首次采集/*.sha256")]:
        if manifest.parent == ROOT and manifest.name.startswith("运行前"):
            continue
        for line in manifest.read_text().splitlines():
            digest, name = line.split(maxsplit=1)
            assert hashlib.sha256((manifest.parent / name).read_bytes()).hexdigest() == digest

    traces = read("取消逐次运行与栈帧-12-07.json")
    check_design(traces, ("version", "case", "repeat"), (("1.13.0", "1.13.2"), CASES, (1, 2, 3)))
    for row in traces:
        cancelled = bool(CASES[row["case"]])
        check_fixture(row, 130 if cancelled else 0)
        if cancelled:
            assert row["event_matches"] == 2
            assert row["event_frames"][1]["path"] == "src/real_command_runner.cc"
            assert row["event_frames"][1]["line"] == 100
        else:
            assert row["event_matches"] is None and not row["event_frames"]
            if row["case"] == "complete":
                assert row["longest_wait_matches"] == 2

    matrix = read("构建来源与跟踪逐次对照-12-07.json")
    builds = ("official-1.13.0", "official-1.13.2", "O0-1.13.0", "O0-1.13.2", "O2-1.13.0")
    assert set(matrix["binary_sha256"]) == set(builds)
    assert len(set(matrix["binary_sha256"].values())) == len(builds)
    check_design(matrix["rows"], ("binary", "traced", "case", "repeat"), (builds, (True, False), CASES, (1, 2)))
    for row in matrix["rows"]:
        cancelled = bool(CASES[row["case"]])
        check_fixture(row, 130 if cancelled and row["binary"] != "official-1.13.0" else 0)
        if row["traced"] and cancelled:
            assert any(wait["name"] == "ppoll" and wait["interrupted"] for wait in row["waits"])
            assert bool(row["event_frames"]) == row["binary"].startswith("O")

    experiment = read("取消状态干预逐次结果-12-07.json")
    interventions = experiment["interventions"]
    assert interventions["force_success"]["replacement"] == "ExitSuccess"
    assert interventions["force_interrupted"]["replacement"] == "ExitInterrupted"
    assert len({row["source_before"] for row in interventions.values()}) == 1
    assert len({row["source_after"] for row in interventions.values()}) == 2
    check_design(experiment["runs"], ("build", "case", "repeat"), (
        ("O0_original", "force_success", "force_interrupted"), CASES, (1, 2)))
    for row in experiment["runs"]:
        check_fixture(row, 130 if CASES[row["case"]] and row["build"] != "force_success" else 0)

    print("定位 24 次：12/12 取消命中第二帧，12/12 阴性对照不选取消帧；6/6 正常构建会命中最长等待栈。")
    print("交叉 80 次：官方旧版 8/8 取消返回 0，同源码本地旧版 16/16 返回 130，官方修复版 8/8 返回 130。")
    print("单点干预 24 次：写成功值 4/4 取消返回 0，写中断值 4/4 返回 130，12/12 正常和空跑对照符合预期。")
    print("四组冻结清单与全部逐次记录通过核验。")


if __name__ == "__main__":
    verify()
