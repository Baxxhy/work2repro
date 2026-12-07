"""Verify the chosen and alternate extra observation on official attrs wheels."""
import argparse
import csv
from fractions import Fraction
import json
from pathlib import Path
import subprocess
import sys
import tempfile
from zipfile import ZipFile

from prepare import ROOT, prior_module

ATTRS_REPORT = "20261207-075355-attrs连续交付的组合义务验证/probe.py"
VERSIONS = ("25.3.0", "25.4.0")


def observe(repository, package_directory):
    reports = {}
    probe = repository / "reports" / ATTRS_REPORT
    with tempfile.TemporaryDirectory(prefix="blind-attrs-recheck-") as workspace:
        for version in VERSIONS:
            wheel = next(package_directory.glob(f"attrs-{version}-*.whl"))
            directory = Path(workspace) / version
            with ZipFile(wheel) as archive:
                archive.extractall(directory)
            command = [sys.executable, "-I", "-B", probe, directory]
            response = [subprocess.check_output(command, text=True, env={"PATH": "/usr/bin:/bin"})
                        for _ in range(2)]
            assert response[0] == response[1]
            reports[version] = json.loads(response[0])
    return reports


def result_key(values):
    return ("pre:" + ":".join(str(int(values[field]))
            for field in ("slots", "keyword_only", "caller_value")))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("repository", type=Path)
    parser.add_argument("wheels", type=Path)
    args = parser.parse_args()
    module = prior_module(args.repository)
    observations = observe(args.repository, args.wheels)
    evidence = json.loads((ROOT / "离线评分观测-12-07.json").read_text())["pre_init"]
    with (ROOT / "逐请求选择与评分-12-07.csv").open(newline="") as table:
        rows = [row for row in csv.DictReader(table) if row["task"] == "pre_init"]
    results, uniform_expected = [], Fraction(0)
    for row in rows:
        plan = json.loads(row["selected"])
        actual_extra = int(row["extra"])
        replacement = max(plan, key=lambda index: module.scope_priority("pre_init", evidence["inputs"][index]))
        per_input = {}
        for index in plan:
            design = evidence["inputs"][index]
            key = result_key(design)
            prior, fixed = (observations[version][key] for version in VERSIONS)
            assert prior["stored"] == fixed["stored"]
            difference = prior["seen"] != fixed["seen"]
            assert difference == bool(evidence["full"][index])
            per_input[index] = {"input": design, "hook_before": prior["seen"][0],
                                "hook_after": fixed["seen"][0], "terminal": fixed["stored"],
                                "distinguishes": difference}
        uniform_expected += Fraction(sum(row["distinguishes"] for row in per_input.values()), 4)
        results.append({"id": row["id"], "model_extra": per_input[actual_extra],
                        "rule_extra": per_input[replacement], "input_results": per_input})
    assert len(results) == 8
    assert all(result["model_extra"]["input"]["keyword_only"] for result in results)
    assert all(not result["model_extra"]["distinguishes"] and result["rule_extra"]["distinguishes"]
               for result in results)
    output = {"plans": results, "expected_hits_if_uniform_extra": float(uniform_expected)}
    (ROOT / "attrs同输入替换观察复核-12-07.json").write_text(
        json.dumps(output, ensure_ascii=False, indent=2) + "\n"
    )
    print("官方 attrs 两版各复跑两次。8 套保持原四输入，原位置检出 0 套，应用先前规则换观察位置后检出 8 套。")
    print(f"在同 8 套各均匀选一次观察位置，检出套数的数学期望为 {uniform_expected}。")


if __name__ == "__main__":
    main()
