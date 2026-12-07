"""Independently enumerate four-input suites and verify matched native runs."""
import argparse
from collections import Counter, defaultdict
from itertools import combinations
import json
from pathlib import Path

from evaluate_budget import ROOT, SOURCES, ripgrep, source, task_from_rows

FIELDS = ("exit", "final_lines", "final_replacements")


def direct(tasks, archived):
    for task in tasks:
        n = len(task.inputs)
        target = (1 << task.targets) - 1
        for kind in ("terminal", "full"):
            masks = getattr(task, kind)
            count = 0
            for a, b, c, d in combinations(range(n), 4):
                count += (masks[a] | masks[b] | masks[c] | masks[d]) == target
            assert archived["four_budget"][task.name][f"{kind}_uniform_success"] == count


def checked_native(raw, summary):
    by_condition = defaultdict(dict)
    for run in raw["runs"]:
        key = run["seed"], run["arm"], run["repeat"], run["version"]
        assert run["input"] not in by_condition[key]
        by_condition[key][run["input"]] = run

    roles = ("14.1.1", "15.0.0")
    hits = Counter()
    for seed, (four, timed) in raw["suites"].items():
        seed = int(seed)
        assert len(four) == len(set(four)) == 4 and timed in four
        for repeat in (1, 2):
            for version in (*roles, "15.1.0"):
                terminal = by_condition[seed, "terminal", repeat, version]
                enriched = by_condition[seed, "one_event", repeat, version]
                assert set(terminal) == set(enriched) == set(four)
                assert all(terminal[i]["window_ms"] == 0 for i in four)
                assert {i for i in four if enriched[i]["window_ms"] == 150} == {timed}
                for i in four:
                    assert all(terminal[i][field] == enriched[i][field] for field in FIELDS)
            fixed = by_condition[seed, "terminal", repeat, "15.1.0"]
            simple_delta = tuple(
                any(by_condition[seed, "terminal", repeat, version][i][field] != fixed[i][field]
                    for i in four for field in FIELDS)
                for version in roles
            )
            scope_fixed = by_condition[seed, "one_event", repeat, "15.1.0"]
            event_diff = (
                by_condition[seed, "one_event", repeat, "15.0.0"][timed]["early_count"]
                != scope_fixed[timed]["early_count"]
            )
            hits[simple_delta, event_diff] += 1
    assert hits == {((True, False), True): 64}
    assert len(raw["runs"]) == 1536
    assert summary["terminal"]["both_targets"] == 0
    assert summary["one_event"]["both_targets"] == 32


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("repository", type=Path)
    args = parser.parse_args()
    tasks = [task_from_rows(task, rows) for spec in SOURCES
             for task, rows in source(args.repository, *spec).items()]
    tasks.append(ripgrep(args.repository))
    archived = json.loads((ROOT / "预算与观察上限-12-07.json").read_text())
    direct(tasks, archived)
    raw = json.loads((ROOT / "四次执行同输入原生复跑-12-07.json").read_text())
    summary = json.loads((ROOT / "四次执行原生对照汇总-12-07.json").read_text())
    checked_native(raw, summary)
    print("16 项任务的全部四输入组合经直接枚举核对。")
    print("32 套 × 2 次独立原生重复的两组终态完全对应，观察窗组均可区分时序。")


if __name__ == "__main__":
    main()
