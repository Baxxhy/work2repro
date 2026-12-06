"""Compare generated four-test suites with exact finite-domain budget baselines."""
from collections import Counter, defaultdict
import csv
from itertools import combinations, product
import json
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parent
MODELS = ("gpt-6-luna", "gpt-6.2-sol")
BUDGET = 4


def key(data):
    return json.dumps(data, sort_keys=True, separators=(",", ":"))


def interactions(inputs):
    """Encode feasible pairs (singletons for a one-field input domain)."""
    names = sorted(inputs[0])
    assert names and all(sorted(row) == names for row in inputs)
    order = min(len(names), 2)
    features = [list(combinations(((name, row[name]) for name in names), order)) for row in inputs]
    vocabulary = {feature: i for i, feature in enumerate(dict.fromkeys(x for row in features for x in row))}
    return [sum(1 << vocabulary[feature] for feature in row) for row in features], len(vocabulary)


def targets(table):
    return [sum(1 << i for i, candidate in enumerate(row["controls"]) if candidate != row["ref"])
            for row in table]


def cumulative_mask(row_masks, indices):
    combined = 0
    for index in indices:
        combined |= row_masks[index]
    return combined


def exact_baselines(tables):
    rows = []
    for task, table in tables.items():
        reach = targets(table)
        pairs, pair_total = interactions([item["input"] for item in table])
        all_targets = (1 << len(table[0]["controls"])) - 1
        assert cumulative_mask(reach, range(len(table))) == all_targets
        for budget in range(1, BUDGET + 1):
            distribution = Counter()
            for picked in combinations(range(len(table)), budget):
                pair_count = cumulative_mask(pairs, picked).bit_count()
                diverse = cumulative_mask(reach, picked) == all_targets
                distribution[pair_count, diverse] += 1
            max_pairs = max(score for score, _ in distribution)
            total = distribution.total()
            reached = sum(count for (_, detect), count in distribution.items() if detect)
            pairwise_count = distribution[max_pairs, False] + distribution[max_pairs, True]
            rows.append({"task": task, "domain": len(table), "targets": all_targets.bit_count(), "budget": budget,
                         "first_full_possible": bool(reached), "all_suites": total, "full_detection": reached,
                         "max_pairs": max_pairs, "pair_total": pair_total, "max_pair_suites": pairwise_count,
                         "max_pair_detects": distribution[max_pairs, True]})
    return rows


def read_cases(model, identifier):
    path = ROOT / model
    status = json.loads((path / f"status-{identifier:02}.json").read_text())
    if not status.get("captured") or status.get("used_tools"):
        raise ValueError("not captured with protocol")
    raw = (path / f"raw-{identifier:02}.txt").read_text().strip()
    wrapped = re.fullmatch(r"```(?:json)?\s*(.*?)\s*```", raw, flags=re.S | re.I)
    record = json.loads(wrapped[1] if wrapped else raw)
    if not isinstance(record, dict) or not isinstance(record.get("cases"), list):
        raise ValueError("wrong outer shape")
    cases = record["cases"]
    if len(cases) != BUDGET:
        raise ValueError("four inputs required")
    return cases


def evaluate_suite(model, entry, table):
    identifier = entry["id"]
    by_input = {key(row["input"]): i for i, row in enumerate(table)}
    selected = []
    try:
        cases = read_cases(model, identifier)
        for case in cases:
            index = by_input[key(case["input"])]
            expected = case["expect"]
            if not isinstance(expected, dict) or not expected or not expected.keys() <= table[index]["ref"].keys():
                raise ValueError("wrong expectation keys")
            if entry["arm"] == "all_observations" and expected.keys() != table[index]["ref"].keys():
                raise ValueError("all observations required")
            selected.append((index, expected))
        if len({index for index, _ in selected}) != BUDGET:
            raise ValueError("duplicate inputs")
    except (ValueError, KeyError, TypeError, FileNotFoundError) as error:
        return {"status": str(error)}, []
    pairs, _ = interactions([item["input"] for item in table])
    all_targets = (1 << len(table[0]["controls"])) - 1
    potential = 0
    projected = 0
    detected = 0
    passed = 0
    assertions = 0
    inputs = []
    for position, (index, expect) in enumerate(selected, 1):
        row = table[index]
        ref_projection = {field: row["ref"][field] for field in expect}
        good = key(ref_projection) == key(expect)
        mask = sum(1 << i for i, test in enumerate(row["controls"]) if key(test) != key(row["ref"]))
        scope = sum(1 << i for i, test in enumerate(row["controls"])
                    if key({field: test[field] for field in expect}) != key(ref_projection))
        potential |= mask
        projected |= scope
        detected |= scope if good else 0
        passed += good
        assertions += len(expect)
        inputs.append({"position": position, "input": key(row["input"]), "expect": key(expect),
                       "ref": key(row["ref"]), "reached": mask, "scope": scope, "valid": good})
    suite = {"status": "scored", "valid_inputs": passed, "assertions": assertions,
             "passes_reference": passed == BUDGET,
             "reachable_targets": potential.bit_count(), "projected_targets": projected.bit_count(),
             "observed_targets": detected.bit_count(), "scope_reaches_all": projected == all_targets,
             "all_targets_reachable": potential == all_targets,
             "success": detected == all_targets and passed == BUDGET,
             "pairs": cumulative_mask(pairs, [index for index, _ in selected]).bit_count()}
    return suite, inputs


def write_csv(name, rows):
    if not rows:
        return
    fields = list(dict.fromkeys(k for row in rows for k in row))
    with (ROOT / name).open("w", newline="") as dest:
        writer = csv.DictWriter(dest, fieldnames=fields, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def main():
    tables = json.loads((ROOT / "hidden.json").read_text())
    entries = json.loads((ROOT / "prompts.json").read_text())
    baseline = exact_baselines(tables)
    write_csv("有限域穷举基线-12-07.csv", baseline)
    counterfactual = []
    for task, table in tables.items():
        final_field = "choice" if task == "switch_group" else "stored"
        final_hits = sum(any(row["ref"][final_field] != control[final_field] for control in row["controls"])
                         for row in table)
        counterfactual.append({"task": task, "cases": len(table), "full_behavior_witnesses": sum(bool(x) for x in targets(table)),
                               "final_value_witnesses": final_hits})
    write_csv("末端结果观察对照-12-07.csv", counterfactual)
    suites = []
    inputs = []
    stats = defaultdict(Counter)
    for model, entry in product(MODELS, entries):
        label = {"model": model, **{k: entry[k] for k in ("id", "task", "arm", "repeat")}}
        suite, rows = evaluate_suite(model, entry, tables[entry["task"]])
        suites.append({**label, **suite})
        inputs.extend({**label, **row} for row in rows)
        for names in (("model", "arm"), ("task", "arm"), ("task",), ("model",)):
            summary = stats[tuple((k, label[k]) for k in names)]
            summary["suites"] += 1
            if suite["status"] != "scored":
                continue
            summary["scored"] += 1
            summary["passes_reference"] += suite["passes_reference"]
            summary["all_targets_reachable"] += suite["all_targets_reachable"]
            summary["scope_reaches_all"] += suite["scope_reaches_all"]
            summary["assertions"] += suite["assertions"]
            summary["success"] += suite["success"]
    write_csv("模型逐套选择-12-07.csv", suites)
    write_csv("模型逐例评分-12-07.csv", inputs)
    summary = [{"group": ",".join(k for k, _ in keys), "name": ",".join(v for _, v in keys),
                **{k: counts[k] for k in ("suites", "scored", "passes_reference",
                                         "all_targets_reachable", "scope_reaches_all", "assertions", "success")}}
               for keys, counts in stats.items()]
    write_csv("模型分组统计-12-07.csv", summary)
    for line in baseline:
        if line["budget"] == BUDGET:
            print(line)
    for line in summary:
        if line["group"] == "model,arm":
            print(line)


if __name__ == "__main__":
    main()
