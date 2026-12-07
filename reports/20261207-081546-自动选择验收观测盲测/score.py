"""Score four-input blind plans using masked native observations."""
import argparse
from collections import Counter
import csv
from fractions import Fraction
import json
from math import comb
from pathlib import Path
from statistics import median

from prepare import ROOT, TASKS, prior_module

ARMS = ("direct", "obligations")


def parse_selection(text, request, event_available):
    text = text.strip()
    if text.startswith("```") and text.endswith("```"):
        text = text.split("\n", 1)[1].rsplit("```", 1)[0]
    body = json.loads(text)
    if not isinstance(body, dict) or set(body) != {"inputs", "extra", "reason"}:
        raise ValueError("response does not have the requested keys")
    choices = body["inputs"]
    if not isinstance(choices, list) or len(choices) != 4 or len(set(choices)) != 4:
        raise ValueError("response does not select four unique inputs")
    if not isinstance(body["reason"], str) or len(body["reason"].split()) > 32:
        raise ValueError("reason must be at most 32 words")
    by_id = {f"I{position + 1:02}": index for position, index in enumerate(request["order"])}
    extra = body["extra"]
    if extra is not None and (not event_available or extra not in choices):
        raise ValueError("extra observation is unavailable at the selected input")
    return [by_id[choice] for choice in choices], by_id[extra] if extra is not None else None


def score_selection(task, selection, extra, module):
    target = (1 << task.targets) - 1
    terminal = module.union(task.terminal[index] for index in selection)
    reached = terminal if extra is None else terminal | task.full[extra]
    oracle = any(terminal | task.full[index] == target for index in selection)
    return {
        "selected": selection, "extra": extra,
        "terminal_targets": terminal.bit_count(), "selected_targets": reached.bit_count(),
        "all_targets": reached == target, "possible_with_best_extra": oracle,
        "failure_kind": "none" if reached == target else ("observation_selection" if oracle else "input_selection"),
    }


def baseline(task, module, event_available):
    k, n = 4, len(task.inputs)
    target = (1 << task.targets) - 1
    if event_available:
        favorable = 0
        for selected, mask in enumerate(task.full):
            other = [value for idx, value in enumerate(task.terminal) if idx != selected]
            for mask_remaining, count in module.uniform_distribution(other, k - 1).items():
                favorable += (mask | mask_remaining == target) * count
        all_possible = n * comb(n - 1, k - 1)
    else:
        favorable = module.uniform_distribution(task.terminal, k)[target]
        all_possible = comb(n, k)
    probability = Fraction(favorable, all_possible)
    features = module.pair_features(task.inputs)
    greedy = Counter()
    for seed in range(module.SEEDS):
        suite = module.greedy_coverage(features, seed, k)
        greedy["first_extra"] += score_selection(
            task, suite, suite[0] if event_available else None, module
        )["all_targets"]
        chosen = max(suite, key=lambda i: module.scope_priority(task.name, task.inputs[i]))
        greedy["manual_rule"] += score_selection(
            task, suite, chosen if event_available else None, module
        )["all_targets"]
    return {
        "uniform_probability": float(probability), "uniform_favorable": favorable,
        "uniform_denominator": all_possible,
        "coverage_first_extra": greedy["first_extra"],
        "coverage_manual_priority": greedy["manual_rule"],
        "coverage_seeds": module.SEEDS,
    }


def evaluate(requests, tasks, contracts, module):
    rows = []
    for request in requests:
        key = request["id"]
        base = ROOT / "响应" / key
        metadata = json.loads((base / "status.json").read_text())
        assert metadata["id"] == key
        selected = {field: request[field] for field in ("id", "task", "model", "arm", "repeat")}
        selected["status"] = metadata["status"]
        selected["output_tokens"] = (metadata.get("usage") or {}).get("output_tokens")
        if metadata["status"] == "captured":
            try:
                selection, extra = parse_selection(
                    (base / "reply.txt").read_text(), request, bool(contracts[request["task"]]["event"])
                )
            except (ValueError, KeyError, TypeError) as error:
                selected["status"] = "invalid"
                selected["diagnostic"] = type(error).__name__
            else:
                selected["status"] = "valid"
                selected.update(score_selection(tasks[request["task"]], selection, extra, module))
        rows.append(selected)
    return rows


def totals(rows):
    result = {}
    for arm in ARMS:
        attempts = [row for row in rows if row["arm"] == arm]
        valid = [row for row in attempts if row["status"] == "valid"]
        tokens = [row["output_tokens"] for row in attempts if row["output_tokens"] is not None]
        result[arm] = {
            "attempts": len(attempts), "valid": len(valid),
            "statuses": dict(Counter(row["status"] for row in attempts)),
            "all_targets": sum(row["all_targets"] for row in valid),
            "possible_if_best_extra": sum(row["possible_with_best_extra"] for row in valid),
            "chosen_extra": sum(row["extra"] is not None for row in valid),
            "input_selection_miss": sum(row["failure_kind"] == "input_selection" for row in valid),
            "observation_selection_miss": sum(row["failure_kind"] == "observation_selection" for row in valid),
            "median_output_tokens": median(tokens) if tokens else None,
        }
    blocks = {
        (row["task"], row["model"], row["repeat"], row["arm"]): row for row in rows
    }
    counts = Counter()
    for task, model, repeat, arm in blocks:
        if arm != "direct":
            continue
        direct, obligations = (blocks[task, model, repeat, variant] for variant in ARMS)
        pair = tuple(row.get("all_targets", False) for row in (direct, obligations))
        counts[("both" if pair == (True, True) else "direct_only" if pair[0]
                else "obligations_only" if pair[1] else "neither")] += 1
    result["paired"] = dict(counts)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("repository", type=Path)
    args = parser.parse_args()
    module = prior_module(args.repository)
    requests = json.loads((ROOT / "冻结请求-12-07.json").read_text())
    contracts = json.loads((ROOT / "contracts.json").read_text())
    raw = json.loads((ROOT / "离线评分观测-12-07.json").read_text())
    tasks = {name: module.Task(**row) for name, row in raw.items()}
    assert len(requests) == 64 and set(tasks) == set(TASKS)
    rows = evaluate(requests, tasks, contracts, module)
    by_task = {task: totals([row for row in rows if row["task"] == task]) for task in TASKS}
    totals_by_model = {
        model: totals([row for row in rows if row["model"] == model])
        for model in sorted({row["model"] for row in rows})
    }
    stages = {
        key: totals([row for row in rows if bool(contracts[row["task"]]["event"]) == needs_event])
        for key, needs_event in (("event_available", True), ("terminal_only", False))
    }
    output = {
        "overall": totals(rows), "by_task": by_task, "by_model": totals_by_model, "by_observation_group": stages,
        "fixed_baselines": {
            name: baseline(task, module, bool(contracts[name]["event"])) for name, task in tasks.items()
        },
    }
    with (ROOT / "逐请求选择与评分-12-07.csv").open("w", newline="") as destination:
        writer = csv.DictWriter(destination, list(dict.fromkeys(key for row in rows for key in row)), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    result = json.dumps(output, ensure_ascii=False, indent=2) + "\n"
    (ROOT / "盲测汇总-12-07.json").write_text(result)
    print(result, end="")


if __name__ == "__main__":
    main()
