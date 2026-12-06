"""Separate scheduling test validity, selected states, and rejection of two controls."""
import csv
from itertools import combinations, product
import json
from pathlib import Path
import sys

root = Path(__file__).resolve().parent


def readback():
    by_state = {}
    with (root / "调度峰值原生执行-12-06.csv").open() as stream:
        for row in csv.DictReader(stream):
            settings = int(row["max_parallel"]), int(row["cpu"]), row["dependent"] == "True"
            value = int(row["observed_peak"])
            assert value == int(row["reported_cpu"])
            if row["binary"] == "round2":
                assert value == int(row["expected_peak"])
            by_state.setdefault(settings, {}).setdefault(row["binary"], []).append(value)
    assert set(by_state) == set(product((1, 3), (1, 3), (False, True)))
    for state in by_state.values():
        assert set(state) == {"round2", "no_parallel_cap", "no_cpu_cap"}
        for role, values in state.items():
            assert len(values) == 3 and len(set(values)) == 1
            state[role] = values[0]
    return by_state


def selected_roles(settings, data, normal="round2"):
    return [
        any(data[key][old] != data[key][normal] for key in settings)
        for old in ("no_parallel_cap", "no_cpu_cap")
    ]


if __name__ == "__main__":
    data = readback()
    writer = csv.writer(sys.stdout, lineterminator="\n")
    if "--enum" in sys.argv:
        options = list(combinations(sorted(data), 4))
        hits = sum(all(selected_roles(suite, data)) for suite in options)
        writer.writerow(["all_suites", "detects_both_with_correct_oracle"])
        writer.writerow([len(options), hits])
        sys.exit()
    writer.writerow(["run", "arm", "valid_input", "correct_checks", "touches_prior_cap",
                     "touches_new_cpu", "paired", "valid_detects_both", "reason"])
    for entry in json.loads((root / "index.json").read_text()):
        i = entry["run"]
        try:
            tests = json.loads((root / f"pred-{i:02}.json").read_text())["cases"]
            settings, assertions = [], []
            for case in tests:
                key = (case["max_parallel"], case["cpu"], case["dependent"])
                result = case["expected_peak"]
                if type(key[0]) is not int or type(key[1]) is not int or type(key[2]) is not bool or type(result) is not int:
                    raise ValueError("schema")
                if key not in data:
                    raise ValueError("outside grid")
                settings.append(key)
                assertions.append(result)
            if len(settings) != 4 or len(set(settings)) != 4:
                raise ValueError("four different settings required")
            correct = sum(data[key]["round2"] == result for key, result in zip(settings, assertions))
            prior, new = selected_roles(settings, data)
            paired = all(sum(x != y for x, y in zip(a, b)) == 1 for a, b in zip(settings[::2], settings[1::2]))
            writer.writerow([i, entry["arm"], True, correct, prior, new, paired, correct == 4 and prior and new, ""])
        except (ValueError, TypeError, OSError, KeyError) as error:
            writer.writerow([i, entry["arm"], False, "", "", "", "", False, type(error).__name__])
