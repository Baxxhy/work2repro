"""Score tests against separate new-only and retained-only historical witnesses."""
from collections import Counter, defaultdict
from itertools import combinations
import csv
import json
from pathlib import Path
import re

from prepare import SMOKE

ROOT = Path(__file__).resolve().parent
HISTORY = {"django": ("Django-5.1.8.json", "Django-5.2.json", "Django-5.2.1.json"),
           "pydantic": ("Pydantic-2.11.10.json", "Pydantic-2.12.0.json", "Pydantic-2.12.4.json")}


def canon(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"))


def tables():
    output = {}
    for task, paths in HISTORY.items():
        data = [{canon(row["input"]): row for row in json.loads((ROOT / p).read_text())["rows"]}
                for p in paths]
        assert data[0].keys() == data[1].keys() == data[2].keys()
        table = {}
        for key, ref in data[2].items():
            assert ref["expected"] == ref["observed"], ref
            early = {k: v for k, v in data[0][key]["observed"].items() if k in ref["expected"]}
            middle = {k: v for k, v in data[1][key]["observed"].items() if k in ref["expected"]}
            new, retain = early != ref["expected"], middle != ref["expected"]
            table[key] = {"input": ref["input"], "correct": ref["expected"], "early": early, "middle": middle,
                          "class": {(True, False): "new_only", (False, True): "retain_only",
                                    (True, True): "both_wrong", (False, False): "same"}[new, retain]}
        for case in SMOKE[task]:
            row = table[canon(case["input"])]
            assert row["early"] == row["correct"] == case["expect"]
        output[task] = table
    return output


def accepts(result, expected):
    return all(key in result and canon(result[key]) == canon(value) for key, value in expected.items())


def score(cases, table):
    if not isinstance(cases, list) or len(cases) != 4:
        raise ValueError("four cases required")
    seen, outcomes = set(), []
    for case in cases:
        identity = canon(case["input"])
        if identity in seen:
            raise ValueError("duplicate cases")
        seen.add(identity)
        r = table[identity]
        expected = case["expect"]
        if not isinstance(expected, dict) or not expected or not expected.keys() <= r["correct"].keys():
            raise ValueError("unknown or empty observed fields")
        outcomes.append({**r, "expect": expected, **{f"accept_{phase}": accepts(r[phase], expected)
                                                     for phase in ("correct", "early", "middle")}})
    green = all(row["accept_correct"] for row in outcomes)
    coverage = {
        "new_witness": any(row["class"] == "new_only" for row in outcomes),
        "retain_witness": any(row["class"] == "retain_only" for row in outcomes),
        "detect_new": any(row["class"] == "new_only" and not row["accept_early"] for row in outcomes),
        "detect_retain": any(row["class"] == "retain_only" and not row["accept_middle"] for row in outcomes),
        "detect_early": any(not row["accept_early"] for row in outcomes),
        "detect_middle": any(not row["accept_middle"] for row in outcomes),
    }
    return {"green": green, **coverage}, outcomes


def evaluate(entry, native):
    location = ROOT / entry["model"]
    identifier = entry["id"]
    path = location / f"status-{identifier:02}.json"
    if not path.exists():
        return "pending", {}, []
    status = json.loads(path.read_text())
    if not status.get("captured") or status.get("used_tools"):
        return "uncaptured", {}, []
    raw = (location / f"raw-{identifier:02}.txt").read_text().strip()
    wrapper = re.fullmatch(r"```(?:json)?\s*(.*?)\s*```", raw, re.S | re.I)
    try:
        data = json.loads(wrapper[1] if wrapper else raw)
        metrics, results = score(data["cases"], native)
    except (ValueError, KeyError, AttributeError, TypeError) as err:
        return "invalid", {"reason": str(err)}, []
    return "scored", metrics, results


def write(name, rows):
    fields = list(dict.fromkeys(key for row in rows for key in row))
    with (ROOT / name).open("w", newline="") as output:
        writer = csv.DictWriter(output, fieldnames=fields, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def baseline(task, table):
    bins = Counter(row["class"] for row in table.values())
    suites = Counter()
    for items in combinations([r["class"] for r in table.values()], 4):
        chosen = set(items)
        pure = {"new_only", "retain_only"} <= chosen
        crude = pure or "both_wrong" in chosen
        suites["four_case_sets"] += 1
        suites["both_historical_versions"] += crude
        suites["both_pure_obligations"] += pure
        suites["false_pure_under_version_rule"] += crude and not pure
        suites["latest_pass_but_accepts_regression"] += "new_only" in chosen and not crude
    return {"task": task, "inputs": len(table), **{key: bins[key] for key in
             ("same", "new_only", "retain_only", "both_wrong")}, **suites}


def main():
    native = tables()
    prompts = json.loads((ROOT / "prompts.json").read_text())
    tallies, raw, groups = [], [], defaultdict(Counter)
    for entry in prompts:
        status, metrics, observations = evaluate(entry, native[entry["task"]])
        row = {k: entry[k] for k in ("id", "model", "task", "arm", "replica")}
        row.update(status=status, **metrics)
        tallies.append(row)
        raw.append({**row, "observations": observations})
        bin = groups[entry["model"], entry["task"], entry["arm"]]
        bin["total"] += 1
        bin[status] += 1
        if not metrics.get("green"):
            continue
        bin["green"] += 1
        strict = metrics["detect_new"] and metrics["detect_retain"]
        broad = metrics["detect_early"] and metrics["detect_middle"]
        bin["green_strict"] += strict
        bin["green_both_versions"] += broad
        bin["green_false_scope"] += broad and not strict
        bin["green_new_accepts_middle"] += metrics["detect_new"] and not metrics["detect_middle"]
        bin["green_new_no_pure_retention"] += metrics["detect_new"] and not metrics["detect_retain"]
    write("真实中间版逐套结果-12-07.csv", tallies)
    write("真实中间版条件汇总-12-07.csv", [
        {"model": m, "task": t, "arm": a, **group} for (m, t, a), group in sorted(groups.items())])
    write("四例预算与版本判据-12-07.csv", [baseline(task, table) for task, table in native.items()])
    (ROOT / "历史见证与逐条断言-12-07.json").write_text(json.dumps(raw, indent=2) + "\n")


if __name__ == "__main__":
    main()
