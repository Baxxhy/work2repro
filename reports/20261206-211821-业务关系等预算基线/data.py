"""Normalize five separately archived native lookup traces to explicit factor grids."""
import argparse
import csv
import json
from pathlib import Path


def read(root, folder, file):
    with (root / folder / file).open() as stream:
        return list(csv.DictReader(stream))


def encoded(settings, fixed, *old):
    return {"settings": settings, "fixed": fixed, "old": list(old)}


def woo(root):
    rows = read(root, "20261206-210857-WooCommerce运费交互验收", "配送规则真实购物车回放-12-06.csv")
    for r in rows:
        assert r["policy"] == r["fixed"]
        yield encoded({"subtotal": r["subtotal"], "display": r["tax_display"],
                       "before_coupon": r["before_coupon"] == "True", "coupon": r["coupon"] == "True"},
                      r["fixed"] == "True", r["old"] == "True")


def pathspec(root):
    rows = read(root, "20261206-203007-真实规则组合回归工具对照", "全量回放-12-06.csv")
    for r in rows:
        if r["phase"] != "grid":
            continue
        tree, middle, leaf = r["path"].split("/")
        assert r["git"] == r["after144"]
        yield encoded({"tree": tree, "middle": middle, "leaf": leaf}, r["after144"] == "True", r["before144"] == "True")


def pandas(root):
    rows = read(root, "20261206-203429-数据分析库规则交互回放", "control-原生结果-12-06.csv")
    for r in rows:
        if r["suite"] != "0":
            continue
        case = json.loads(r["input"])
        fixed = json.loads(r["2.0.0"])
        assert fixed == json.loads(r["oracle"])
        yield encoded({"kind": case["kind"], "observed": case["observed"], "dropna": case["dropna"],
                       "has_missing": None in case["keys"]}, fixed,
                      *(json.loads(r[v]) for v in ("1.4.4", "1.5.0", "1.5.1")))


def packaging(root):
    rows = read(root, "20261206-203830-需求交互样本库与跨版本核验", "control-版本原生回放-12-06.csv")
    for r in rows:
        if r["suite"] != "0" or int(r["case"]) > 16:
            continue
        spec_epoch, _, release = r["spec"].removeprefix("==").removesuffix(".*").rpartition("!")
        candidate_epoch, _, candidate = r["candidate"].rpartition("!")
        assert r["oracle"] == r["after712"]
        yield encoded({"spec_epoch_nonzero": bool(spec_epoch),
                       "short": len(candidate.split(".")) < len(release.split(".")),
                       "matching_digit": candidate.split(".")[0] == release.split(".")[0],
                       "same_epoch": (candidate_epoch or "0") == (spec_epoch or "0")},
                      r["after712"] == "True", r["before712"] == "True")


def oscar(root):
    folder = "20261206-204241-真实购物车状态验收回放"
    fixed_rows = read(root, folder, "修复版固定回放-12-06.csv")
    old_rows = read(root, folder, "缺陷版固定回放-12-06.csv")
    for fixed, old in zip(fixed_rows, old_rows, strict=True):
        axes = ("open", "saved", "guest")
        assert all(fixed[a] == old[a] for a in axes)
        assert fixed["oracle"] == fixed["actual"]
        yield encoded({axis: fixed[axis] == "True" for axis in axes},
                      json.loads(fixed["actual"]), json.loads(old["actual"]))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("reports", type=Path)
    args = parser.parse_args()
    builders = {"woocommerce": woo, "pathspec": pathspec, "pandas": pandas, "packaging": packaging, "oscar": oscar}
    print(json.dumps({name: list(function(args.reports)) for name, function in builders.items()}, indent=2))
