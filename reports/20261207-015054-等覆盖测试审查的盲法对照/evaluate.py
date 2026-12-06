"""Score preregistered choices and do not count presentation order as an independent case."""
from collections import Counter, defaultdict
from itertools import product
import csv
import json
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parent
MODELS = ("gpt-6-luna", "gpt-6.2-sol")
ARMS = ("direct", "counterfactual", "given_fault")


def result(model, entry):
    number = entry["id"]
    status_path = ROOT / model / f"status-{number:02}.json"
    if not status_path.exists():
        return "pending", "", ""
    status = json.loads(status_path.read_text())
    if not status.get("captured") or status.get("used_tools"):
        return "uncaptured", "", ""
    text = (ROOT / model / f"raw-{number:02}.txt").read_text().strip()
    wrapper = re.fullmatch(r"```(?:json)?\s*(.*?)\s*```", text, flags=re.S | re.I)
    try:
        payload = json.loads(wrapper[1] if wrapper else text)
        choice = payload["choice"].strip().lower()
        reason = payload["reason"].strip()
    except (ValueError, KeyError, AttributeError, TypeError):
        return "invalid", "", ""
    if choice not in ("a", "b", "tie"):
        return "invalid", choice, reason
    if choice == "tie":
        return "tie", choice, reason
    return ("correct" if choice == entry["expected"].lower() else "weaker"), choice.upper(), reason


def output(name, data):
    keys = list(dict.fromkeys(key for row in data for key in row))
    with (ROOT / name).open("w", newline="") as destination:
        writer = csv.DictWriter(destination, fieldnames=keys, lineterminator="\n")
        writer.writeheader()
        writer.writerows(data)


def main():
    entries = json.loads((ROOT / "prompts.json").read_text())
    decisions = []
    buckets = defaultdict(list)
    for model, entry in product(MODELS, entries):
        status, choice, reason = result(model, entry)
        row = {"model": model, **{key: entry[key] for key in ("id", "task", "arm", "expected")},
               "status": status, "choice": choice, "reason": reason}
        decisions.append(row)
        buckets[model, entry["arm"], entry["task"]].append(row)
    output("逐次审查-12-07.csv", decisions)

    by_task = []
    for (model, arm, task), rows in buckets.items():
        assert {r["expected"] for r in rows} == {"A", "B"}
        state = Counter(row["status"] for row in rows)
        stable = state["correct"] == 2
        side_fixed = rows[0]["choice"] in ("A", "B") and rows[0]["choice"] == rows[1]["choice"]
        by_task.append({"model": model, "arm": arm, "task": task, "correct": state["correct"],
                        "tie": state["tie"], "weaker": state["weaker"], "stable_correct": stable,
                        "position_only": side_fixed, "pending": state["pending"],
                        "uncaptured_or_invalid": state["uncaptured"] + state["invalid"]})
    output("按任务对换后统计-12-07.csv", by_task)

    aggregate = []
    for model, arm in product(MODELS, ARMS):
        taskrows = [r for r in by_task if r["model"] == model and r["arm"] == arm]
        total = {key: sum(row[key] for row in taskrows) for key in ("correct", "tie", "weaker",
                 "pending", "uncaptured_or_invalid", "stable_correct", "position_only")}
        aggregate.append({"model": model, "arm": arm, "independent_tasks": len(taskrows), **total})
    output("模型和条件汇总-12-07.csv", aggregate)
    print(*aggregate, sep="\n")


if __name__ == "__main__":
    main()
