"""Compare fixed execution budgets on native historical test evidence."""
import argparse
from collections import Counter, defaultdict
from dataclasses import dataclass
from fractions import Fraction
from itertools import combinations
import csv
import json
from math import comb
from pathlib import Path
from random import Random
import subprocess

ROOT = Path(__file__).resolve().parent
SOURCES = (
    ("205bf007f0ab7b8e7726817dddbfdf70d43aa52c", "20261207-012140-需求场景预算与候选对照/hidden.json"),
    ("5fcb1aaa9f0a2350456fa518cab6839a70a308cc", "20261207-012647-独立CLI与对象契约核验/hidden.json"),
    ("770eedda1652894ce410937e16e87e676e9c5c91", "20261207-013305-发布记录分层取样与功能漏检/hidden.json"),
    ("770eedda1652894ce410937e16e87e676e9c5c91", "20261207-013305-发布记录分层取样与功能漏检/Polars补充/hidden.json"),
)
RG_SOURCE = (
    "cbd51ae010dad6c610b8f1f3024253c338e99e91",
    "20261207-080300-终态验收等预算与时序复核/时序窗口逐次原生复跑-12-07.json",
)
CLICK_SOURCE = (
    "4c04760434fced3dd809a2bfdc19e12efe4a44b1", "20261207-074313-Click选项连续交付前瞻验证/"
)
EXTRA_FIELDS = {
    "pre_init": "pre_init",
    "transformer_alias": "seen",
    "ripgrep": "early_count",
}
SEEDS = 256


@dataclass
class Task:
    name: str
    inputs: list
    terminal: list
    full: list
    targets: int


def source(repository, revision, path):
    data = subprocess.check_output(
        ["git", "-C", str(repository), "show", f"{revision}:reports/{path}"], text=True
    )
    return json.loads(data)


def uniform_distribution(masks, budget):
    ways = [Counter() for _ in range(budget + 1)]
    ways[0][0] = 1
    for index, mask in enumerate(masks, 1):
        for used in range(min(index, budget), 0, -1):
            for earlier, count in ways[used - 1].items():
                ways[used][earlier | mask] += count
    assert sum(ways[budget].values()) == comb(len(masks), budget)
    return ways[budget]


def observation_budget(task, budget, extra):
    reachable = [[set() for _ in range(extra + 1)] for _ in range(budget + 1)]
    reachable[0][0].add(0)
    for index, (terminal, full) in enumerate(zip(task.terminal, task.full), 1):
        for used in range(min(index, budget), 0, -1):
            for upgraded in range(extra, -1, -1):
                reachable[used][upgraded].update(mask | terminal for mask in reachable[used - 1][upgraded])
                if upgraded and terminal != full:
                    reachable[used][upgraded].update(mask | full for mask in reachable[used - 1][upgraded - 1])
    return max(mask.bit_count() for upgrade in reachable[budget] for mask in upgrade)


def mask_from_outcome(reference, controls, excluded):
    def projection(value):
        return {key: label for key, label in value.items() if key != excluded}
    return sum(1 << i for i, value in enumerate(controls) if projection(reference) != projection(value))


def task_from_rows(name, records):
    inputs = [row["input"] for row in records]
    terminal = [mask_from_outcome(row["ref"], row["controls"], EXTRA_FIELDS.get(name)) for row in records]
    full = [mask_from_outcome(row["ref"], row["controls"], None) for row in records]
    return Task(name, inputs, terminal, full, len(records[0]["controls"]))


def ripgrep(repository):
    raw = source(repository, *RG_SOURCE)
    fields = ("exit", "final_lines", "final_replacements", "early_count")
    groups = defaultdict(dict)
    for run in raw:
        if run["window_ms"] != 750:
            continue
        key = run["case"], run["version"]
        values = {field: run[field] for field in fields}
        if run["repeat"] == 1:
            groups[key] = values
        else:
            assert groups[key] == values
    records = []
    history = ("14.1.1", "15.0.0")
    for case in sorted({key for key, _ in groups}):
        values = json.loads(case)
        records.append({
            "input": values, "ref": groups[case, "15.1.0"],
            "controls": [groups[case, version] for version in history],
        })
    assert len(records) == 93
    return task_from_rows("ripgrep", records)


def pair_features(inputs):
    keys = sorted(inputs[0])
    pairs = tuple(combinations(keys, min(2, len(keys))))
    features = [
        tuple(tuple((key, row[key]) for key in fields) for fields in pairs)
        for row in inputs
    ]
    ids = {item: i for i, item in enumerate(dict.fromkeys(item for row in features for item in row))}
    return [sum(1 << ids[item] for item in row) for row in features]


def greedy_coverage(features, seed, count):
    order = list(range(len(features)))
    Random(seed).shuffle(order)
    coverage = 0
    chosen = []
    for _ in range(count):
        index = max(order, key=lambda index: (features[index] & ~coverage).bit_count())
        coverage |= features[index]
        order.remove(index)
        chosen.append(index)
    return chosen


def union(values):
    result = 0
    for value in values:
        result |= value
    return result


def scope_priority(name, values):
    if name == "pre_init":
        return (values["caller_value"], not values["keyword_only"])
    if name == "transformer_alias":
        return (not values["provided"], values["rename_in_transformer"])
    if name == "ripgrep":
        return (values["buffer"] == "line", values["json"] and values["replace"] is not None)
    return (False,)


def budget_rows(task):
    n = len(task.inputs)
    eligible = (1 << task.targets) - 1
    assert len({json.dumps(x, sort_keys=True) for x in task.inputs}) == n
    assert all((a & b) == a for a, b in zip(task.terminal, task.full))
    assert union(task.full) == eligible
    features = pair_features(task.inputs)
    suites = [greedy_coverage(features, seed, min(8, n)) for seed in range(SEEDS)]
    for budget in dict.fromkeys((1, 2, 4, min(8, n), n)):
        final = uniform_distribution(task.terminal, budget)
        complete = uniform_distribution(task.full, budget)
        suites_here = [suite[:budget] for suite in suites] if budget != n else [list(range(n))] * SEEDS
        greedy_counts = Counter()
        for suite in suites_here:
            compact = union(task.terminal[index] for index in suite)
            extensive = union(task.full[index] for index in suite)
            selected = max(suite, key=lambda index: scope_priority(task.name, task.inputs[index]))
            gated = compact | task.full[selected]
            for projection, value in (("terminal", compact), ("one_event", gated), ("full", extensive)):
                greedy_counts[projection] += value == eligible
        yield {
            "task": task.name, "domain_size": n, "targets": task.targets,
            "budget": budget, "suites": comb(n, budget),
            "terminal_uniform_success": final[eligible], "full_uniform_success": complete[eligible],
            "terminal_max_targets": max(mask.bit_count() for mask in final),
            "full_max_targets": max(mask.bit_count() for mask in complete),
            "one_event_max_targets": observation_budget(task, budget, 1),
            "greedy_repetitions": SEEDS, "greedy_terminal_success": greedy_counts["terminal"],
            "greedy_one_event_success": greedy_counts["one_event"], "greedy_full_success": greedy_counts["full"],
        }


def check_click(repository):
    commit, directory = CLICK_SOURCE
    parent_name = "s1-m1-4"
    version = source(repository, commit, directory + f"交付/{parent_name}/result.json")
    parent = version["runs"][0]["results"]
    cases = [key for key in parent if key.startswith("prompt_label_")]
    output = {}
    for name in ("s1-m1-4-s2-2", "s1-m1-4-wide"):
        child = source(repository, commit, directory + f"交付/{name}/result.json")
        after = child["runs"][0]["results"]
        lost = [key for key in cases if parent[key]["exit"] == 0 and after[key]["exit"] != 0]
        assert len(cases) == 5 and len(lost) == 3
        assert after["prompt_label_typed"]["exit"] == 0
        output[name] = {"input_domain": len(cases), "terminal_witnesses": lost}
    return {"distinct_parents": 1, "children": output}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("repository", type=Path)
    args = parser.parse_args()
    tasks = []
    for spec in SOURCES:
        tasks.extend(task_from_rows(task, rows) for task, rows in source(args.repository, *spec).items())
    tasks.append(ripgrep(args.repository))
    assert len(tasks) == 16
    rows = [row for task in tasks for row in budget_rows(task)]
    with (ROOT / "逐任务执行预算-12-07.csv").open("w", newline="") as output:
        writer = csv.DictWriter(output, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    four = [row for row in rows if row["budget"] == 4]
    all_inputs = [row for row in rows if row["budget"] == row["domain_size"]]
    summary = {
        "tasks": len(tasks), "targets": sum(task.targets for task in tasks),
        "distinct_task_input_pairs": sum(len(task.inputs) for task in tasks),
        "always_invisible_from_terminal": [
            {"task": task.name, "targets": [k for k in range(task.targets) if not union(task.terminal) & (1 << k)]}
            for task in tasks if union(task.full) != union(task.terminal)
        ],
        "max_targets_terminal_all": sum(row["terminal_max_targets"] for row in all_inputs),
        "max_targets_terminal_four": sum(row["terminal_max_targets"] for row in four),
        "max_targets_one_event_four": sum(row["one_event_max_targets"] for row in four),
        "max_targets_full_four": sum(row["full_max_targets"] for row in four),
        "four_budget": {row["task"]: row for row in four},
        "uniform_four_task_macro": {
            kind: float(sum(Fraction(row[f"{kind}_uniform_success"], row["suites"]) for row in four) / len(four))
            for kind in ("terminal", "full")
        },
        "click_new_deliveries": check_click(args.repository),
    }
    text = json.dumps(summary, ensure_ascii=False, indent=2) + "\n"
    (ROOT / "预算与观察上限-12-07.json").write_text(text)
    print(text, end="")


if __name__ == "__main__":
    main()
