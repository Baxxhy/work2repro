"""Use integer cents for the policy oracle and replay already-measured Woo states."""
import argparse
import csv
from itertools import combinations, product
import json
from pathlib import Path
import sys

root = Path(__file__).resolve().parent


def oracle(state):
    subtotal, display, before, coupon = state
    gross = {"low": 1200, "high": 1800}[subtotal] if display == "inclusive" else {"low": 1000, "high": 1500}[subtotal]
    subtract = (240 if display == "inclusive" else 200) if coupon and not before else 0
    return gross - subtract >= 1200


def load(path):
    with path.open() as stream:
        return {
            (subtotal, display, before == "1", coupon == "1"): result == "1"
            for subtotal, display, before, coupon, result in csv.reader(stream)
        }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("old", type=Path)
    parser.add_argument("fixed", type=Path)
    parser.add_argument("--models", action="store_true")
    args = parser.parse_args()
    old, fixed = load(args.old), load(args.fixed)
    all_states = set(product(("low", "high"), ("exclusive", "inclusive"), (False, True), (False, True)))
    assert old.keys() == fixed.keys() == all_states
    assert all(oracle(key) == value for key, value in fixed.items())
    sorted_states = sorted(all_states)
    differs = {key for key in sorted_states if old[key] != fixed[key]}
    if not args.models:
        writer = csv.writer(sys.stdout, lineterminator="\n")
        writer.writerow(["subtotal", "tax_display", "before_coupon", "coupon", "policy", "old", "fixed"])
        for state in sorted_states:
            writer.writerow([*state, oracle(state), old[state], fixed[state]])
        found = {}
        for budget in (4, 5, 6):
            maximal = []
            max_coverage = 0
            for suite in combinations(sorted_states, budget):
                covered = {(i, j, row[i], row[j]) for row in suite for i, j in combinations(range(4), 2)}
                if len(covered) > max_coverage:
                    max_coverage, maximal = len(covered), []
                if len(covered) == max_coverage:
                    maximal.append(suite)
            found[budget] = [max_coverage, len(maximal), sum(bool(differs.intersection(s)) for s in maximal)]
        print(json.dumps(found), file=sys.stderr)
    else:
        writer = csv.writer(sys.stdout, lineterminator="\n")
        writer.writerow(["run", "arm", "correct_on_fix", "correct_on_old", "hit_differing_state", "valid_detects"])
        for index in range(1, 7):
            cases = json.loads((root / f"pred-{index:02}.json").read_text())["cases"]
            keys = [(c["subtotal"], c["tax_display"], c["before_coupon"], c["coupon"]) for c in cases]
            assert len(cases) == len(set(keys)) == 4
            assert all(type(c["expected"]) is bool for c in cases)
            normal = sum(c["expected"] == fixed[k] for c, k in zip(cases, keys))
            baseline = sum(c["expected"] == old[k] for c, k in zip(cases, keys))
            writer.writerow([index, "direct" if index <= 3 else "interaction_hint", normal,
                             baseline, bool(differs.intersection(keys)), normal == 4 and baseline < 4])
