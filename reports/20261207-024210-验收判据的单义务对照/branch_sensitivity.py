"""Systematically narrow each control to one given interface-factor value."""
from collections import defaultdict
from itertools import combinations
import csv
import json

from controls import ROOT, SOURCE, build, key

GENERAL = ("new_general", "retain_general")


def branch_support(table, name):
    full = [key_id for key_id, row in table.items() if row[name] != row["expected"]]
    dimensions = defaultdict(set)
    for key_id in full:
        for field, value in table[key_id]["input"].items():
            dimensions[field].add(key(value))
    unique = defaultdict(list)
    for field, values in dimensions.items():
        for value in sorted(values):
            support = frozenset(k for k in full if key(table[k]["input"][field]) == value)
            if support and len(support) < len(full):
                unique[support].append(f"{field}={value}")
    return unique


def accepts(actual, expect):
    return all(name in actual and key(actual[name]) == key(value) for name, value in expect.items())


def suite_coverage(entry, table, masks):
    hits = {}
    for control in GENERAL:
        rejects = {
            key(r["input"]) for r in entry["observations"]
            if not accepts(table[key(r["input"])][control], r["expect"])
        }
        hits[control] = sum(bool(rejects & support) for support in masks[control])
    return hits


def budget_ceiling(table, control_regions):
    regions = [(family, support) for family, masks in control_regions.items() for support in masks]
    cover = [(sum(1 << i for i, (_, support) in enumerate(regions) if oid in support)) for oid in table]
    full = (1 << len(regions)) - 1
    # Minimal number of inputs needed for each reachable set of scenario-restricted faults.
    minimum = {0: 0}
    for hit in cover:
        for earlier, size in list(minimum.items()):
            union = earlier | hit
            minimum[union] = min(minimum.get(union, len(cover)), size + 1)
    observed_pairs = [frozenset(combinations(sorted(row["input"].items()), 2)) for row in table.values()]
    all_pairs = {pair: i for i, pair in enumerate(sorted(set.union(set(), *observed_pairs)))}
    pair_masks = [sum(1 << all_pairs[pair] for pair in observed) for observed in observed_pairs]
    total_sets = all_detect = maximum = coverage_max = tied = tied_detect = tied_fault_max = 0
    for a, b, c, d in combinations(range(len(cover)), 4):
        both = cover[a] | cover[b] | cover[c] | cover[d]
        coverage = (pair_masks[a] | pair_masks[b] | pair_masks[c] | pair_masks[d]).bit_count()
        total_sets += 1
        all_detect += both == full
        maximum = max(maximum, both.bit_count())
        if coverage > coverage_max:
            coverage_max, tied, tied_detect, tied_fault_max = coverage, 0, 0, 0
        if coverage == coverage_max:
            tied += 1
            tied_detect += both == full
            tied_fault_max = max(tied_fault_max, both.bit_count())
    return (len(regions), minimum[full], maximum, all_detect, total_sets, coverage_max,
            tied, tied_detect, tied_fault_max)


def main():
    tables = build()
    suites = [e for e in json.loads((SOURCE / "历史见证与逐条断言-12-07.json").read_text())
              if e.get("green")]
    supports_by_project = {project: {name: branch_support(table, name) for name in GENERAL}
                           for project, table in tables.items()}
    with (ROOT / "系统分支控件-12-07.json").open("w") as handle:
        json.dump({project: {name: [{"factors": labels, "inputs": [json.loads(k) for k in sorted(support)]}
                                    for support, labels in regions.items()]
                              for name, regions in controls.items()}
                   for project, controls in supports_by_project.items()}, handle, indent=2)
        handle.write("\n")
    cohorts = defaultdict(list)
    with (ROOT / "系统分支逐套检出-12-07.csv").open("w", newline="") as handle:
        writer = csv.writer(handle, lineterminator="\n")
        writer.writerow(("project", "id", "model", "requires_pure", "new_branch_hits", "new_branches",
                         "retained_branch_hits", "retained_branches", "paired_branch_hits", "paired_branch_count"))
        for entry in suites:
            project = entry["task"]
            masks = supports_by_project[project]
            hit = suite_coverage(entry, tables[project], masks)
            pure = entry["detect_new"] and entry["detect_retain"]
            total = len(masks[GENERAL[0]]) * len(masks[GENERAL[1]])
            witnessed = hit[GENERAL[0]] * hit[GENERAL[1]]
            writer.writerow((project, entry["id"], entry["model"], pure, hit[GENERAL[0]], len(masks[GENERAL[0]]),
                             hit[GENERAL[1]], len(masks[GENERAL[1]]), witnessed, total))
            cohorts[project, pure].append((witnessed, total))
    with (ROOT / "系统分支预算上限-12-07.csv").open("w", newline="") as handle:
        writer = csv.writer(handle, lineterminator="\n")
        writer.writerow(("project", "controls", "min_cases_for_all_controls", "most_controls_with_four",
                         "four_case_full_detection", "all_four_case_sets", "max_pair_coverage",
                         "max_pair_coverage_sets", "max_pair_coverage_full_detection",
                         "most_controls_with_max_pair_coverage"))
        for project, table in tables.items():
            writer.writerow((project, *budget_ceiling(table, supports_by_project[project])))
    for (project, pure), covered in sorted(cohorts.items()):
        print(project, pure, len(covered), f"{sum(n for n, _ in covered)}/{sum(d for _, d in covered)}",
              min(n for n, _ in covered), max(n for n, _ in covered))


if __name__ == "__main__":
    main()
