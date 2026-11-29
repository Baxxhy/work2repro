"""核对作者公开记录中的任务数量、项目分布和 Astropy 原例。"""
import argparse
import csv
from collections import Counter, defaultdict
from hashlib import sha256
import json
from pathlib import Path
import sys


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("full", type=Path)
    parser.add_argument("lite", type=Path)
    args = parser.parse_args()
    data = args.full.read_bytes()
    expected = "86c8b78c344b7c47d9d107ecf76f5ef2bbc98ec4b649e6c02d9313fa03445739"
    if sha256(data).hexdigest() != expected:
        raise ValueError("完整版与本次核查的作者版本不同")
    records = [json.loads(line) for line in data.splitlines() if line.strip()]
    tasks = {(r["instance_id"], r["spec"]["spec_id"]): r for r in records}
    lite = [tuple(line.split("\t")) for line in args.lite.read_text().splitlines()
            if line.strip() and not line.startswith("#")]
    if len(tasks) != len(records) or len(tasks) != 291 or len(set(lite)) != len(lite) or len(lite) != 100:
        raise ValueError("两份清单的条数或任务主键有误")
    if not set(lite).issubset(tasks):
        raise ValueError("轻量版存在完整版以外的任务")

    feature = "astropy__astropy.b0db0daa.test_realizations.5b9cf523.lv1"
    invalid_type = tasks[feature, "S16"]
    same_object = tasks[feature, "S15"]
    assert "TypeError" in invalid_type["spec"]["text"] and "(Cosmology, int, float)" in invalid_type["mutant_patch"]
    assert "unchanged" in same_object["spec"]["text"] and "_rebuilt" in same_object["mutant_patch"]
    assert "S15" in {p["spec_id"] for p in invalid_type["metadata"]["preservation_probes"]}

    full_counts = Counter()
    projects = defaultdict(set)
    for instance, _ in tasks:
        project = instance.partition(".")[0]
        full_counts[project] += 1
        projects[project].add(instance)
    lite_counts = Counter(instance.partition(".")[0] for instance, _ in lite)
    features = {instance for instance, _ in tasks}
    assert len(projects) == 13 and len(features) == 30 and features == {instance for instance, _ in lite}
    writer = csv.writer(sys.stdout, delimiter="\t", lineterminator="\n")
    writer.writerow(["仓库", "功能数", "完整版任务数", "完整版占比", "轻量版任务数"])
    for name in sorted(projects, key=lambda key: (-full_counts[key], key)):
        count = full_counts[name]
        writer.writerow([name.replace("__", "/"), len(projects[name]), count, f"{100 * count / len(tasks):.1f}%", lite_counts[name]])
    writer.writerow(["合计", len(features), len(tasks), "100.0%", len(lite)])


if __name__ == "__main__":
    main()
