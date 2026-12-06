"""Enumerate outcome-blind pairwise selection against four archived native grids."""
import argparse
import csv
from itertools import combinations
import json
import sys
from pathlib import Path


def load(root, folder, file):
    with (root / folder / file).open() as stream:
        return list(csv.DictReader(stream))


def pathspec(root):
    rows = load(root, "20261206-203007-真实规则组合回归工具对照", "全量回放-12-06.csv")
    for row in rows:
        if row["phase"] != "grid":
            continue
        tree, middle, leaf = row["path"].split("/")
        assert row["git"] == row["after144"]
        yield (tree == "node_modules", middle.startswith("."), leaf.startswith(".")), (
            row["before144"] != row["after144"],
        )


def pandas(root):
    rows = load(root, "20261206-203429-数据分析库规则交互回放", "control-原生结果-12-06.csv")
    for row in rows:
        if row["suite"] != "0":
            continue
        case = json.loads(row["input"])
        oracle = json.loads(row["oracle"])
        assert json.loads(row["2.0.0"]) == oracle
        yield (case["kind"] == "categorical", case["observed"], case["dropna"], None in case["keys"]), (
            *(json.loads(row[version]) != oracle for version in ("1.4.4", "1.5.0", "1.5.1")),
        )


def packaging(root):
    rows = load(root, "20261206-203830-需求交互样本库与跨版本核验", "control-版本原生回放-12-06.csv")
    for row in rows:
        if row["suite"] != "0" or int(row["case"]) > 16:
            continue
        prefix = row["spec"].removeprefix("==").removesuffix(".*")
        spec_epoch, _, spec_release = prefix.rpartition("!")
        candidate_epoch, _, candidate_release = row["candidate"].rpartition("!")
        assert row["oracle"] == row["after712"]
        yield ("!" in prefix, len(candidate_release.split(".")) < len(spec_release.split(".")),
               candidate_release.split(".")[0] == spec_release.split(".")[0],
               (spec_epoch or "0") == (candidate_epoch or "0")), (row["before712"] != row["after712"],)


def cart(root):
    folder = "20261206-204241-真实购物车状态验收回放"
    fixed = load(root, folder, "修复版固定回放-12-06.csv")
    bug = load(root, folder, "缺陷版固定回放-12-06.csv")
    for standard, old in zip(fixed, bug, strict=True):
        factors = tuple(standard[k] == "True" for k in ("open", "saved", "guest"))
        assert factors == tuple(old[k] == "True" for k in ("open", "saved", "guest"))
        assert standard["oracle"] == standard["actual"]
        yield factors, (json.loads(standard["actual"]) != json.loads(old["actual"]),)


def summarize(cases, size):
    assert len({factors for factors, _ in cases}) == len(cases)
    masks = []
    for factors, differences in cases:
        coverage = 0
        for ordinal, (i, j) in enumerate(combinations(range(len(factors)), 2)):
            coverage |= 1 << (4 * ordinal + 2 * factors[i] + factors[j])
        detection = sum(1 << i for i, detected in enumerate(differences) if detected)
        masks.append((coverage, detection))
    full_pairwise = (1 << (4 * len(list(combinations(range(len(cases[0][0])), 2))))) - 1
    all_versions = (1 << len(cases[0][1])) - 1
    total = hits = max_coverage = best_total = best_hits = 0
    for suite in combinations(masks, size):
        covered = detected = 0
        for coverage, detection in suite:
            covered |= coverage
            detected |= detection
        hit = (detected == all_versions)
        total += 1
        hits += hit
        count = covered.bit_count()
        if count > max_coverage:
            max_coverage, best_total, best_hits = count, 0, 0
        if count == max_coverage:
            best_total += 1
            best_hits += hit
    return len(cases), size, full_pairwise.bit_count(), max_coverage, total, hits, best_total, best_hits


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("reports", type=Path)
    args = parser.parse_args()
    writer = csv.writer(sys.stdout, lineterminator="\n")
    writer.writerow(["project", "grid", "budget", "full_pair_count", "maximum_pair_count",
                     "all_suites", "all_detect", "max_coverage_suites", "max_coverage_detect"])
    for loader in (pathspec, pandas, packaging, cart):
        cases = list(loader(args.reports))
        for size in (4, 5, 6, 8):
            writer.writerow((loader.__name__, *summarize(cases, size)))
