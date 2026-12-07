"""Replay the four-input ripgrep comparison on actual processes."""
import argparse
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
import importlib.util
from itertools import product
import json
from pathlib import Path
from random import Random
from statistics import median

from evaluate_budget import ROOT, greedy_coverage, pair_features, ripgrep, scope_priority

WINDOW = 150
VERSIONS = ("14.1.1", "15.0.0", "15.1.0")
SEEDS = tuple(range(32))
TERMINAL = ("exit", "final_lines", "final_replacements")
SUPPLIED_REPLAY = "20261207-080300-终态验收等预算与时序复核/replay_windows.py"


def load_replay(repository):
    path = repository / "reports" / SUPPLIED_REPLAY
    spec = importlib.util.spec_from_file_location("ripgrep_native_measure", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.measure


def select_suites(task):
    features = pair_features(task.inputs)
    suites = {}
    for seed in SEEDS:
        chosen = greedy_coverage(features, seed, 4)
        inspected = max(chosen, key=lambda index: scope_priority("ripgrep", task.inputs[index]))
        suites[seed] = (chosen, inspected)
    return suites


def compare(runs):
    grouped = defaultdict(dict)
    for row in runs:
        key = row["seed"], row["arm"], row["repeat"]
        identity = row["input"], row["version"]
        assert identity not in grouped[key]
        grouped[key][identity] = row
    results = {}
    for seed in SEEDS:
        for arm in ("terminal", "one_event"):
            compared = []
            for repeat in (1, 2):
                pairs = grouped[seed, arm, repeat]
                assert len(pairs) == 12
                inputs = {index for index, _ in pairs}
                observed = {version: [] for version in VERSIONS}
                for index in sorted(inputs):
                    for version in VERSIONS:
                        row = pairs[index, version]
                        fields = (*TERMINAL, "early_count") if row["window_ms"] else TERMINAL
                        assert row["exit"] in (0, 1)
                        observed[version].append(tuple(row[name] for name in fields))
                target_found = {
                    "missing_replacement": observed["14.1.1"] != observed["15.1.0"],
                    "delayed_delivery": observed["15.0.0"] != observed["15.1.0"],
                }
                compared.append((observed, target_found))
            assert compared[0] == compared[1]
            results[seed, arm] = compared[0][1]
    return results


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("repository", type=Path)
    parser.add_argument("binaries", type=Path)
    args = parser.parse_args()
    repository = args.repository.resolve()
    measure = load_replay(repository)
    task = ripgrep(repository)
    suites = select_suites(task)
    commands = []
    for seed, (suite, inspected) in suites.items():
        for arm, version, repeat, index in product(("terminal", "one_event"), VERSIONS, (1, 2), suite):
            window_ms = WINDOW if arm == "one_event" and index == inspected else 0
            commands.append((seed, arm, version, repeat, index, window_ms))

    def execute(command):
        seed, arm, version, repeat, index, window_ms = command
        observation = measure(args.binaries / version / "rg", task.inputs[index], window_ms)
        return {"seed": seed, "arm": arm, "version": version, "repeat": repeat,
                "input": index, "window_ms": window_ms, **observation}

    Random(908155).shuffle(commands)
    with ThreadPoolExecutor(max_workers=12) as pool:
        runs = list(pool.map(execute, commands))
    runs.sort(key=lambda row: (row["seed"], row["arm"], row["version"], row["repeat"], row["input"]))
    outcomes = compare(runs)
    stats = {}
    for arm in ("terminal", "one_event"):
        arm_runs = [row for row in runs if row["arm"] == arm]
        totals = defaultdict(float)
        for row in arm_runs:
            totals[row["seed"], row["version"], row["repeat"]] += row["elapsed_ms"]
        stats[arm] = {
            "suites": len(SEEDS),
            "distinct_suites": len({tuple(sorted(suite)) for suite, _ in suites.values()}),
            "process_executions": len(arm_runs),
            "processes_with_event_window": sum(row["window_ms"] > 0 for row in arm_runs),
            "replacement_target": sum(outcomes[seed, arm]["missing_replacement"] for seed in SEEDS),
            "timing_target": sum(outcomes[seed, arm]["delayed_delivery"] for seed in SEEDS),
            "both_targets": sum(all(outcomes[seed, arm].values()) for seed in SEEDS),
            "median_sum_of_four_process_ms": round(median(totals.values()), 2),
        }
    (ROOT / "四次执行同输入原生复跑-12-07.json").write_text(json.dumps(
        {"suites": suites, "inputs": task.inputs, "runs": runs}, ensure_ascii=False, indent=2
    ) + "\n")
    text = json.dumps(stats, ensure_ascii=False, indent=2) + "\n"
    (ROOT / "四次执行原生对照汇总-12-07.json").write_text(text)
    print(text, end="")


if __name__ == "__main__":
    main()
