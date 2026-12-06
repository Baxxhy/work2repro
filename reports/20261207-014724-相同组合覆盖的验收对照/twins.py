"""Find four-test suites with identical observed factor pairs yet different historical detection."""
from collections import defaultdict
from itertools import combinations
import csv
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SOURCES = {
    "equal-budget": "20261207-012140-需求场景预算与候选对照/hidden.json",
    "independent": "20261207-012647-独立CLI与对象契约核验/hidden.json",
    "release": "20261207-013305-发布记录分层取样与功能漏检/hidden.json",
    "release-polars": "20261207-013305-发布记录分层取样与功能漏检/Polars补充/hidden.json",
}


def disjunction(masks, indexes):
    result = 0
    for index in indexes:
        result |= masks[index]
    return result


def probe(table):
    fields = sorted(table[0]["input"])
    keys = tuple(combinations(fields, min(2, len(fields))))
    values = [[tuple((k, row["input"][k]) for k in pair) for pair in keys] for row in table]
    items = {feature: i for i, feature in enumerate(dict.fromkeys(f for row in values for f in row))}
    coverage = [sum(1 << items[feature] for feature in row) for row in values]
    reach = [sum(1 << i for i, outcome in enumerate(row["controls"]) if outcome != row["ref"]) for row in table]
    full = (1 << len(table[0]["controls"])) - 1
    bins = defaultdict(lambda: [0, 0, None, None])
    max_pairs = 0
    for suite in combinations(range(len(table)), 4):
        fingerprint = disjunction(coverage, suite)
        passes = disjunction(reach, suite) == full
        num = int(passes)
        bucket = bins[fingerprint]
        bucket[num] += 1
        if bucket[2 + num] is None:
            bucket[2 + num] = suite
        max_pairs = max(max_pairs, fingerprint.bit_count())

    mixed = [(bits, row) for bits, row in bins.items() if row[0] and row[1]]
    summary = {
        "inputs": len(table), "witnesses_any_target": sum(bool(mask) for mask in reach),
        "targets": full.bit_count(), "factor_pairs": len(items), "max_pairs": max_pairs,
        "all_suites": sum(row[0] + row[1] for row in bins.values()),
        "all_detect": sum(row[1] for row in bins.values()),
        "fingerprints": len(bins), "mixed_fingerprints": len(mixed),
        "suites_in_mixed_fingerprints": sum(row[0] + row[1] for _, row in mixed),
        "mixed_at_max_coverage": sum(bits.bit_count() == max_pairs for bits, _ in mixed),
        "full_pairwise_mixed": sum(bits.bit_count() == len(items) for bits, _ in mixed),
    }
    if not mixed:
        return summary, None
    bits, row = max(mixed, key=lambda pair: (pair[0].bit_count(), min(pair[1][:2])))
    case_records = []
    for label, suite in (("misses_at_least_one_target", row[2]), ("detects_all_targets", row[3])):
        assert disjunction(coverage, suite) == bits
        case_records.append({"status": label, "rows": [table[i] for i in suite],
                             "detected_controls_mask": disjunction(reach, suite)})
    assert case_records[0]["detected_controls_mask"] != full == case_records[1]["detected_controls_mask"]
    return summary, {"covered_pairs": bits.bit_count(), "examples": case_records}


def main():
    data = []
    examples = {}
    for source, file in SOURCES.items():
        tables = json.loads((ROOT.parent / file).read_text())
        for task, table in tables.items():
            record, pair = probe(table)
            data.append({"batch": source, "task": task, **record})
            if pair:
                examples[task] = pair
    assert len(data) == 15
    with (ROOT / "等组合覆盖的逐任务结果-12-07.csv").open("w", newline="") as dest:
        writer = csv.DictWriter(dest, fieldnames=data[0].keys(), lineterminator="\n")
        writer.writeheader()
        writer.writerows(data)
    (ROOT / "相同覆盖的原生正反例-12-07.json").write_text(json.dumps(examples, ensure_ascii=False, indent=2) + "\n")
    for r in data:
        print(r["task"], r["all_detect"], r["all_suites"], r["mixed_fingerprints"],
              r["mixed_at_max_coverage"], r["full_pairwise_mixed"])


if __name__ == "__main__":
    main()
