"""Re-score earlier mlpipe observations using both shape and independent arithmetic."""
import argparse
from collections import Counter
import json
import math
from pathlib import Path

from compare import ROOT, source


def main():
    arg = argparse.ArgumentParser(description=__doc__)
    arg.add_argument("diagnostics", type=Path)
    args = arg.parse_args()
    provenance = {}
    batches = [source(args.diagnostics, f"20261207-034426-*/mlpipe状态波动{x}-12-07.json",
                      provenance) for x in ("实测", "独立复测")]
    rows = []
    for repeat, data in enumerate(batches, 1):
        expected = data["expected_losses"]
        states = {}
        for name in ("round1", "round2", "full_env_control"):
            samples = data[name]["sample_loss_values"]
            derived = []
            first, second, *_ = expected
            for sample in samples:
                numbers = [sample.get(k) for k in expected]
                shape = sample.keys() == expected.keys() and all(
                    type(x) in (float, int) and math.isfinite(x) for x in numbers
                )
                weak = sample[first] is not None and sample[second] is not None and sample[first] != sample[second]
                derived.append(dict(shape=shape, weak=weak, exact=sample == expected))
            assert len(derived) == data[name]["number"]
            assert sum(x["weak"] for x in derived) == data[name]["official_predicate_pass"]
            assert sum(x["exact"] for x in derived) == data[name]["exact_loss_pass"]
            states[name] = derived
        flips = Counter((a["weak"], b["weak"])
                        for a, b in zip(states["round1"], states["round2"], strict=True))
        rows.append(dict(batch=repeat, pairs=sum(flips.values()),
                         weak_pass_to_fail=flips[(True, False)],
                         weak_fail_to_pass=flips[(False, True)],
                         weak_pass_to_fail_both_well_formed=sum(
                            a["weak"] and not b["weak"] and a["shape"] and b["shape"]
                            for a, b in zip(states["round1"], states["round2"], strict=True)),
                         healthy_exact=sum(x["exact"] for x in states["full_env_control"]),
                         incorrect_well_formed=sum(x["shape"] and not x["exact"] for name in ("round1", "round2")
                                                  for x in states[name])))
    (ROOT / "波动案例重复复算-12-07.json").write_text(json.dumps(
        dict(rows=rows, provenance=provenance), ensure_ascii=False, indent=2
    ) + "\n")
    print(rows)


if __name__ == "__main__":
    main()
