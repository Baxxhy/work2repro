"""Score predictions by the already calibrated outcomes and separate validity and selection."""
import csv
from itertools import product
import json
from pathlib import Path
import sys

root = Path(__file__).resolve().parent
tasks = json.loads((root / "tasks.json").read_text())
splits = json.loads((root / "index.json").read_text())
data = json.loads((root / "native.json").read_text())


def serialized(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"))


def outcome_key(axes, settings):
    if not isinstance(settings, dict) or settings.keys() != axes.keys():
        raise ValueError("axes")
    return tuple(serialized(settings[name]) for name in axes)


def verify_suite(entry, readback):
    mistake = ""
    indices = []
    predictions = []
    try:
        raw = json.loads((root / f"pred-{entry['run']:02}.json").read_text())
        axes = tasks[entry["task"]]["axes"]
        cases = raw["cases"]
        if len(cases) != 4:
            raise ValueError("case count")
        for case in cases:
            key = outcome_key(axes, case["settings"])
            if key not in readback:
                raise ValueError("outside grid")
            indices.append(key)
            predictions.append(case["expected"])
        if len(set(indices)) != 4:
            raise ValueError("identical settings")
    except (OSError, ValueError, KeyError, TypeError) as error:
        mistake = type(error).__name__ + " " + str(error)
        return False, "", "", "", False, False, mistake

    observed = [readback[key] for key in indices]
    correct = sum(serialized(p) == serialized(row["fixed"]) for p, row in zip(predictions, observed))
    hits = [any(serialized(row["fixed"]) != serialized(row["old"][i]) for row in observed)
            for i in range(len(observed[0]["old"]))]
    pair_valid = all(sum(x != y for x, y in zip(left, right)) == 1
                     for left, right in zip(indices[::2], indices[1::2]))
    return True, correct, sum(hits), len(hits), pair_valid, correct == 4 and all(hits), mistake


if __name__ == "__main__":
    writer = csv.writer(sys.stdout, lineterminator="\n")
    writer.writerow(["run", "task", "arm", "replicate", "valid_inputs", "correct_on_fixed",
                     "old_targets_touched", "old_targets", "paired", "valid_detects", "error"])
    readbacks = {}
    for name, rows in data.items():
        axes = tasks[name]["axes"]
        readback = {outcome_key(axes, r["settings"]): r for r in rows}
        assert len(readback) == len(rows)
        expected = {tuple(serialized(value) for value in values) for values in product(*axes.values())}
        assert set(readback) == expected
        readbacks[name] = readback
    for e in splits:
        writer.writerow([*e.values(), *verify_suite(e, readbacks[e["task"]])])
