"""Score one observation site with frozen execution evidence."""
from collections import Counter
import csv
import json
from statistics import median

from prepare import ROOT, TASKS

INFOS = ("contract", "source")
MODES = ("direct", "predictions")
IDS = ("C1", "C2", "C3", "C4")


def load(filename):
    return json.loads((ROOT / filename).read_text())


def matched(left, right):
    return type(left) is type(right) and left == right


def different(pair):
    first, second = pair
    return "unknown" not in pair and not matched(first, second)


def decode(blob, request):
    text = blob.strip()
    if text.startswith("```") and text.endswith("```"):
        text = text.split("\n", 1)[1].rsplit("```", 1)[0]
    payload = json.loads(text)
    mode = request["mode"]
    substantive = "extra" if mode == "direct" else "predictions"
    if (not isinstance(payload, dict) or set(payload) != {substantive, "reason"}
            or not isinstance(payload["reason"], str) or len(payload["reason"].split()) > 32):
        raise ValueError("invalid schema or reason length")
    if mode == "direct":
        return IDS.index(payload["extra"]), None
    rows = payload["predictions"]
    if not isinstance(rows, list) or len(rows) != len(IDS):
        raise ValueError("expected one prediction per frozen input")
    mapped = {}
    for row in rows:
        if not isinstance(row, dict) or set(row) != {"id", "required", "implementation"}:
            raise ValueError("invalid prediction fields")
        identity = row["id"]
        if identity not in IDS or identity in mapped:
            raise ValueError("invalid or repeated input ID")
        pair = row["required"], row["implementation"]
        if not all(type(value) in (int, str, type(None)) for value in pair):
            raise ValueError("event value must be an integer, string or null")
        mapped[identity] = pair
    predictions = [mapped[identity] for identity in IDS]
    chosen = next((index for index, pair in enumerate(predictions) if different(pair)), 0)
    return chosen, predictions


def measure(request, observed):
    trace = ROOT / "响应" / request["id"]
    status = json.loads((trace / "status.json").read_text())
    row = {field: request[field] for field in ("id", "plan", "task", "model", "info", "mode")}
    row["status"] = status["status"]
    row["tokens"] = (status.get("usage") or {}).get("output_tokens")
    task = observed["evidence"][request["task"]]
    indexes = request["positions"]
    terminal = 0
    for index in indexes:
        terminal |= task["terminal"][index]
    target = (1 << task["targets"]) - 1
    row["terminal_pass"] = terminal == target
    row["possible"] = any(terminal | task["full"][index] == target for index in indexes)
    if row["status"] != "captured":
        return row
    try:
        selected, predictions = decode((trace / "reply.txt").read_text(), request)
    except (ValueError, KeyError, TypeError) as error:
        row["status"] = "invalid"
        row["detail"] = type(error).__name__
        return row
    actual = [observed["event_truth"][request["task"]][str(i)] for i in indexes]
    index = indexes[selected]
    row.update({
        "status": "valid", "extra_index": index, "extra_local": IDS[selected],
        "event_distinguishes": different(actual[selected]), "all_targets": terminal | task["full"][index] == target,
        "selected_inputs": indexes,
    })
    if predictions is not None:
        row["event_predictions"] = predictions
        row["required_correct"] = sum(matched(left[0], right[0]) for left, right in zip(predictions, actual))
        row["implementation_correct"] = sum(matched(left[1], right[1]) for left, right in zip(predictions, actual))
        row["divergence_correct"] = sum(different(left) == different(right) for left, right in zip(predictions, actual))
        row["no_predicted_difference"] = not any(different(pair) for pair in predictions)
    return row


def stats(rows):
    report = {}
    for info in INFOS:
        for mode in MODES:
            key = f"{info}/{mode}"
            subset = [row for row in rows if row["info"] == info and row["mode"] == mode]
            ok = [row for row in subset if row["status"] == "valid"]
            tokens = [row["tokens"] for row in subset if row["tokens"] is not None]
            report[key] = {
                "attempts": len(subset), "valid": len(ok), "statuses": dict(Counter(row["status"] for row in subset)),
                "all_targets": sum(row["all_targets"] for row in ok),
                "event_distinguishes": sum(row["event_distinguishes"] for row in ok),
                "possible": sum(row["possible"] for row in subset),
                "median_output_tokens": median(tokens) if tokens else None,
            }
            if mode == "predictions":
                report[key].update({
                    "predicted_fields": 4 * len(ok),
                    "required_correct": sum(row["required_correct"] for row in ok),
                    "implementation_correct": sum(row["implementation_correct"] for row in ok),
                    "divergence_correct": sum(row["divergence_correct"] for row in ok),
                    "no_predicted_difference": sum(row["no_predicted_difference"] for row in ok),
                })
    checked = {(row["plan"], row["info"], row["mode"]): row for row in rows}
    comparisons = {}
    for key, left, right in (
        ("source_vs_contract_direct", (INFOS[0], MODES[0]), (INFOS[1], MODES[0])),
        ("source_vs_contract_predictions", (INFOS[0], MODES[1]), (INFOS[1], MODES[1])),
        ("predictions_vs_direct_contract", (INFOS[0], MODES[0]), (INFOS[0], MODES[1])),
        ("predictions_vs_direct_source", (INFOS[1], MODES[0]), (INFOS[1], MODES[1])),
    ):
        counts = Counter()
        for plan in sorted({row["plan"] for row in rows}):
            pair = (checked[plan, *left].get("all_targets", False), checked[plan, *right].get("all_targets", False))
            counts[("both" if pair == (True, True) else "left_only" if pair[0]
                    else "right_only" if pair[1] else "neither")] += 1
        comparisons[key] = dict(counts)
    report["paired"] = comparisons
    return report


def main():
    requests = load("冻结请求-12-07.json")
    observed = load("原生评分证据-12-07.json")
    assert len(requests) == 96
    rows = [measure(request, observed) for request in requests]
    results = {
        "overall": stats(rows),
        "by_task": {task: stats([row for row in rows if row["task"] == task]) for task in TASKS},
        "by_model": {model: stats([row for row in rows if row["model"] == model])
                     for model in sorted({record["model"] for record in rows})},
    }
    with (ROOT / "逐请求评分-12-07.csv").open("w", newline="") as output:
        writer = csv.DictWriter(output, list(dict.fromkeys(key for row in rows for key in row)), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    body = json.dumps(results, ensure_ascii=False, indent=2) + "\n"
    (ROOT / "源码与预测汇总-12-07.json").write_text(body)
    print(body, end="")


if __name__ == "__main__":
    main()
