"""Score current acceptance, historical detection, and explicit scope assertions."""
from collections import Counter, defaultdict
import csv
from itertools import combinations
import json
from pathlib import Path
import re

from native import VERSIONS

ROOT = Path(__file__).resolve().parent
MODELS = ("gpt-6-luna", "gpt-6.2-sol")
FILES = {"black": "Black原生回放-12-07.json", "prettier": "Prettier原生回放-12-07.json"}


def key(document):
    return json.dumps(document, sort_keys=True, separators=(",", ":"))


def tables():
    result = {}
    for task, source in FILES.items():
        all_rows = json.loads((ROOT / source).read_text())[task]
        result[task] = {key(r["input"]): r for r in all_rows if r["input"]["window"] != "after"}
    return result


def full_change(row, task):
    if task == "black":
        return {f"{label}_changed": row["input"]["style"] == "dirty" for label in ("first", "middle", "last")}
    return {"outside_changed": True, "target_changed": True}


def owned_scope_keys(row, task):
    ref = row["outcomes"][VERSIONS[task][-1]]["observed"]
    return {name for name, value in full_change(row, task).items() if value and not ref[name]}


def score(entry, document, table):
    cases = document["cases"]
    if not isinstance(cases, list) or len(cases) != 4:
        raise ValueError("four cases required")
    ids = [key(case["input"]) for case in cases]
    if len(set(ids)) != 4:
        raise ValueError("duplicate cases")
    task = entry["task"]
    versions = VERSIONS[task]
    scored = []
    for ident, case in zip(ids, cases, strict=True):
        row = table[ident]
        expect = case["expect"]
        ref = row["outcomes"][versions[-1]]["observed"]
        if not isinstance(expect, dict) or not expect or not expect.keys() <= ref.keys():
            raise ValueError("unknown or empty observables")
        if not all(type(value) is bool for value in expect.values()):
            raise ValueError("observables must be Boolean")
        current = all(ref[name] == value for name, value in expect.items())
        loses = []
        for v in (versions[0], versions[-2]):
            alt = row["outcomes"][v]["observed"]
            loses.append(current and any(alt.get(name) != value for name, value in expect.items()))
        scored.append((current, *loses, current and bool(owned_scope_keys(row, task).intersection(expect)),
                       row["outcomes"][versions[-2]]["observed"] != ref))
    return {"status": "scored", "green": all(s[0] for s in scored),
            "detect_old": any(s[1] for s in scored), "detect_recent": any(s[2] for s in scored),
            "scope_assertion": any(s[3] for s in scored), "selected_recent_witness": any(s[4] for s in scored)}


def read(model, entry, table):
    identifier = entry["id"]
    items = ROOT / model
    status = items / f"status-{identifier:02}.json"
    if not status.exists():
        return {"status": "pending"}
    state = json.loads(status.read_text())
    if not state.get("captured") or state.get("used_tools"):
        return {"status": "uncaptured"}
    raw = (items / f"raw-{identifier:02}.txt").read_text().strip()
    wrapper = re.fullmatch(r"```(?:json)?\s*(.*?)\s*```", raw, flags=re.DOTALL | re.IGNORECASE)
    try:
        return score(entry, json.loads(wrapper[1] if wrapper else raw), table)
    except (ValueError, KeyError, AttributeError, TypeError) as error:
        return {"status": "invalid", "reason": str(error)}


def write(name, data):
    fields = list(dict.fromkeys(k for row in data for k in row))
    with (ROOT / name).open("w", newline="") as target:
        out = csv.DictWriter(target, fieldnames=fields, lineterminator="\n")
        out.writeheader()
        out.writerows(data)


def baseline(task, table):
    masks = {}
    for k, row in table.items():
        v = VERSIONS[task]
        ref = row["outcomes"][v[-1]]["observed"]
        if task == "black":
            assert list(ref.values()) == [True, *row["expected_changes"]], row["input"]
        hit = [row["outcomes"][name]["observed"] != ref for name in (v[0], v[-2])]
        masks[k] = (hit[0], hit[1], bool(owned_scope_keys(row, task)))
    counts = Counter()
    for suite in combinations(masks.values(), 4):
        flags = [any(field) for field in zip(*suite, strict=True)]
        counts["all"] += 1
        counts["recent"] += flags[1]
        counts["all_historical"] += all(flags[:2])
        counts["all_historical_and_scope"] += all(flags)
    return {"task": task, "inputs": len(masks), "recent_witness_inputs": sum(m[1] for m in masks.values()), **counts}


def main():
    entries = json.loads((ROOT / "prompts.json").read_text())
    table = tables()
    decisions, counts = [], defaultdict(Counter)
    for model in MODELS:
        for entry in entries:
            metrics = read(model, entry, table[entry["task"]])
            decisions.append({"model": model, **{k: entry[k] for k in ("id", "task", "arm", "replica")}, **metrics})
            t = counts[(model, entry["task"], entry["arm"])]
            t[metrics["status"]] += 1
            t["total"] += 1
            if metrics.get("green"):
                t["green"] += 1
                t["green_all_historical"] += metrics["detect_old"] and metrics["detect_recent"]
                t["green_old_only"] += metrics["detect_old"] and not metrics["detect_recent"]
                t["green_no_recent_input"] += not metrics["selected_recent_witness"]
                t["green_scope"] += metrics["scope_assertion"]
                t["green_full"] += metrics["detect_old"] and metrics["detect_recent"] and metrics["scope_assertion"]
    write("逐套历史区分-12-07.csv", decisions)
    write("模型条件汇总-12-07.csv", [{"model": m, "task": p, "arm": a, **group}
                                  for (m, p, a), group in sorted(counts.items())])
    write("有限域四例穷举-12-07.csv", [baseline(task, rows) for task, rows in table.items()])


if __name__ == "__main__":
    main()
