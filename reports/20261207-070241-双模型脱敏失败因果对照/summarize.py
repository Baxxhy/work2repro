"""Summarize the native controls and match direct diagnostics to earlier flip records."""
import argparse
from collections import Counter, defaultdict
import csv
import hashlib
import json
from pathlib import Path
import re


PATTERN = re.compile(r'origin_step=round-(\d+) requirement_ref=(\S+).*? status=(\S+).*? scenario="([^"]*)"')
DIAGNOSTIC = {"deepseek": "unknown op mask", "doubao": "flag provided but not defined: -seed"}


def statuses(path):
    raw = path.read_bytes()
    rows = defaultdict(list)
    for line in raw.decode().splitlines():
        if line.startswith("CASE_RESULT ") and (match := PATTERN.search(line)):
            phase, req, status, name = match.groups()
            key = phase, req, name
            rows[key].append((status, line))
    return rows, hashlib.sha256(raw).hexdigest()


def csv_output(path, rows):
    with path.open("w") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def main(args):
    data = json.loads((args.output / "双模型逐次复跑-12-07.json").read_text())
    outcomes = defaultdict(list)
    for row in data["runs"]:
        key = tuple(row[name] for name in ("model", "version", "case", "with_seed"))
        outcomes[key].append({k: v for k, v in row.items() if k != "repeat"})
    assert len(outcomes) == 48 and all(len(v) == 3 and v[0] == v[1] == v[2] for v in outcomes.values())
    csv_output(args.output / "双模型条件配对-12-07.csv",
               [{k: v for k, v in rows[0].items() if k != "rows"} | {"repeat_n": len(rows)}
                for rows in outcomes.values()])
    index = list(csv.DictReader(args.index.open()))
    joined = []
    stats = {}
    for model in DIAGNOSTIC:
        root = getattr(args, model)
        before, sha_before = statuses(root / "round-9/verifier/test-stdout.txt")
        after, sha_after = statuses(root / "round-10/verifier/test-stdout.txt")
        relevant = {(r["origin"], r["requirement"], r["scenario"]) for r in index
                    if r["trial"] == root.parent.name and r["round"] == "10"}
        matched = Counter()
        for key, items in after.items():
            visible = [(status, line) for status, line in items if DIAGNOSTIC[model] in line]
            if not visible:
                continue
            (status, _), = visible
            previous = {flag for flag, _ in before.get(key, [])}
            assert len(previous) == 1, key
            original = previous.pop()
            matched["diagnostic_observed"] += 1
            if key in relevant:
                assert status == "fail" and original == "success", key
                matched["matched_strict_flips"] += 1
            joined.append(dict(model=model, requirement=key[1], scenario=key[2], origin=key[0],
                               previous=original, current=status, in_candidate_index=key in relevant,
                               matched_diagnostic=DIAGNOSTIC[model]))
        stats[model] = dict(candidate_flips=len(relevant), **matched,
                            round9_sha256=sha_before, round10_sha256=sha_after)
    assert [stats[m]["matched_strict_flips"] for m in DIAGNOSTIC] == [1, 14]
    assert [stats[m]["candidate_flips"] for m in DIAGNOSTIC] == [43, 65]
    csv_output(args.output / "原日志直接诊断配对-12-07.csv", joined)
    (args.output / "汇总-12-07.json").write_text(json.dumps(stats, indent=2) + "\n")
    candidates = list(csv.DictReader(args.previous.open()))
    for suffix, title, reason in (
        ("ZK2ek9X", "已确认脱敏分发退化",
         "恢复旧 impl.go 后 mask 分支丢失。固定输入组件复跑确认，日志中 1/43 直接记录 unknown op mask。其他旧失败待分项归因。"),
        ("M27dkAx", "已确认变换参数退化",
         "重写 runTransform 时删除 seed；固定输入下只在带 seed 时失败。日志中 14/65 直接记录参数拒绝。其他旧失败待分项归因。"),
    ):
        candidate, = [r for r in candidates if r["trial"].endswith(suffix) and r["round"] == "10"]
        assert candidate["status"] == "待原生复跑"
        candidate["status"] = title
        candidate["evidence"] = reason
    csv_output(args.output / "三十七个候选更新-12-07.csv", candidates)
    assert len(candidates) == 37 and len([c for c in candidates if c["status"] == "待原生复跑"]) == 18
    print(f"{len(data['runs'])} component invocations in {len(outcomes)} cells with 3 consistent repeats.")
    print("2 candidates gained a confirmed specific regression. 19/37 have at least one adjudicated mechanism.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("output", "deepseek", "doubao", "index", "previous"):
        parser.add_argument(name, type=Path)
    main(parser.parse_args())
