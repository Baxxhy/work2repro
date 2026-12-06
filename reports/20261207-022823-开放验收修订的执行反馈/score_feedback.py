"""Execute matched repairs with the same runner and historical witness definitions."""
from argparse import ArgumentParser
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
import csv
from functools import partial
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parent
PRIOR = ROOT.parent / "20261207-022001-连续需求开放式验收"
sys.path.insert(0, str(PRIOR))

from replay import assert_case, evaluate_run  # noqa: E402
from width_sensitivity import repairs_width  # noqa: E402

METRICS = ("green", "full", "width_full", "recent_witness", "width_witness", "new_witness_input",
           "new_width_input", "same_inputs", "changed_assertions_only")


def dump_csv(path, rows):
    fields = list(dict.fromkeys(name for row in rows for name in row))
    with path.open("w", newline="") as output:
        writer = csv.DictWriter(output, fieldnames=fields, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def input_key(case):
    return json.dumps(case["input"], sort_keys=True)


def annotate(older, newer):
    previous = {input_key(c): c["expect"] for c in older["cases"]}
    revised = {input_key(c): c["expect"] for c in newer["cases"]}
    masks = [c["witness_recent"] or (newer["task"] == "prettier" and repairs_width(c)) for c in newer["cases"]]
    width_rejection = any(w and c["correct"] and not assert_case(c["recent"], c["expect"])
                          for c, w in zip(newer["cases"], masks, strict=True))
    green = newer.get("green", False)
    acceptance = green and newer["reject_prior"] and newer["reject_scope"]
    return {
        "green": green,
        "full": acceptance and newer["reject_recent"],
        "width_full": acceptance and width_rejection,
        "recent_witness": newer.get("witness_recent", False),
        "width_witness": any(masks),
        "new_witness_input": any(c["witness_recent"] and input_key(c) not in previous for c in newer["cases"]),
        "new_width_input": any(w and input_key(c) not in previous for c, w in zip(newer["cases"], masks, strict=True)),
        "same_inputs": previous.keys() == revised.keys(),
        "changed_assertions_only": previous.keys() == revised.keys() and previous != revised,
    }


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("formats", type=Path)
    parser.add_argument("nushell", type=Path)
    parser.add_argument("--workers", type=int, default=8)
    args = parser.parse_args()
    sources = json.loads((PRIOR / "开放测试逐次执行-12-07.json").read_text())
    originals = {(e["model"], e["id"]): e for e in sources if e["variant"] == "primary"}
    entries = json.loads((ROOT / "prompts.json").read_text())
    payload = [
        (entry["model"], {**entry, "replica": originals[entry["model"], entry["old_id"]]["replica"]},
         ROOT / entry["model"], "feedback_repair") for entry in entries
    ]
    executor = partial(evaluate_run, formats=args.formats, nushell=args.nushell)
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        outcomes = list(pool.map(executor, payload))
    pairs, groups, tallies, raw = defaultdict(dict), defaultdict(Counter), [], []
    for entry, (_, outcomes) in zip(entries, outcomes, strict=True):
        base = originals[entry["model"], entry["old_id"]]
        result = annotate(base, outcomes)
        row = {**{k: entry[k] for k in ("model", "id", "old_id", "task", "old_arm", "arm", "category")},
               "status": outcomes["status"], "reason": outcomes.get("reason", ""), **result}
        tallies.append(row)
        raw.append({**row, "cases": outcomes["cases"]})
        pairs[(entry["model"], entry["old_id"])][entry["arm"]] = row
        for project, category in ((entry["task"], entry["category"]), ("all", "all")):
            counts = groups[(project, category, entry["arm"])]
            counts["total"] += 1
            counts["scored"] += outcomes["status"] == "scored"
            counts.update({key: result[key] for key in METRICS})

    comparisons = []
    for (model, oid), conditions in pairs.items():
        blind, feedback = conditions["blind_repair"], conditions["current_feedback"]
        comparisons.append({"model": model, "old_id": oid, "task": blind["task"], "category": blind["category"],
                            **{f"{label}_{metric}": row[metric] for label, row in (("blind", blind), ("feedback", feedback))
                               for metric in METRICS}})
    (ROOT / "修订逐条执行-12-07.json").write_text(json.dumps(raw, indent=2) + "\n")
    dump_csv(ROOT / "修订逐套结果-12-07.csv", tallies)
    dump_csv(ROOT / "修订逐对比较-12-07.csv", comparisons)
    dump_csv(ROOT / "修订条件汇总-12-07.csv",
             [{"task": p, "category": c, "arm": a, **v} for (p, c, a), v in sorted(groups.items())])


if __name__ == "__main__":
    main()
