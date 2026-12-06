"""Sensitivity analysis for equivalent encodings in observed Babel expectations."""
import codecs
import csv
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def semantics(task, output):
    if task != "babel":
        return output
    label = output.get("encoding")
    return {**output, "encoding": codecs.lookup(label).name if label else label}


def main():
    suites = list(csv.DictReader((ROOT / "模型逐套选择-12-07.csv").open()))
    inputs = list(csv.DictReader((ROOT / "模型逐例评分-12-07.csv").open()))
    hidden = json.loads((ROOT / "hidden.json").read_text())
    checked = {}
    for task, table in hidden.items():
        for row in table:
            ref = semantics(task, row["ref"])
            previous = semantics(task, row["controls"][0])
            checked[(task, json.dumps(row["input"], sort_keys=True, separators=(",", ":")))] = (ref, previous)
    output = []
    for suite in suites:
        if suite["status"] != "scored":
            continue
        selected = [r for r in inputs if (r["model"], r["id"]) == (suite["model"], suite["id"])]
        matched = []
        detected = []
        for row in selected:
            expected = semantics(row["task"], json.loads(row["expect"]))
            current, before = checked[(row["task"], row["input"])]
            matched.append(expected == current)
            detected.append(expected == current and expected != before)
        output.append({"model": suite["model"], "id": suite["id"], "task": suite["task"],
                       "arm": suite["arm"], "strict_detects": suite["success"] == "True",
                       "semantic_detects": len(matched) == 4 and all(matched) and any(detected)})
    with (ROOT / "语义等价复核-12-07.csv").open("w", newline="") as destination:
        writer = csv.DictWriter(destination, fieldnames=output[0].keys(), lineterminator="\n")
        writer.writeheader()
        writer.writerows(output)
    print(len(output), sum(r["strict_detects"] for r in output), sum(r["semantic_detects"] for r in output))


if __name__ == "__main__":
    main()
