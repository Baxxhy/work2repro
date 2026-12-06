"""Score the six model-predicted suites using the unmodified Java versions."""
import csv
import json
from pathlib import Path
import sys

root = Path(__file__).resolve().parent
with (root / "字符串行为三版本回放-12-06.csv").open() as stream:
    data = list(csv.DictReader(stream))
assert len(data) == 72

versions = ("7d44bb7", "87ef955", "bcf8fbb")
observed = {
    (r["revision"][:7], r["mode"], r["scenario"], r["api"]): r["result"]
    for r in data
}
assert len(observed) == len(data)
conditions = ("latest", "latest", "history", "history", "history_and_tests", "history_and_tests")
results = []
for index, condition in enumerate(conditions, 1):
    cases = json.loads((root / f"pred-{index:02}.json").read_text())["cases"]
    checks = {
        (case["mode"], case["scenario"], case["api"]): str(case["expect"]).lower()
        if isinstance(case["expect"], bool) else str(case["expect"])
        for case in cases
    }
    assert len(checks) == len(cases) == 6
    first, second, final = versions
    verdicts = {v: sum(observed[v, *key] == expected for key, expected in checks.items())
                for v in versions}
    results.append({
        "run": index,
        "condition": condition,
        "checks": len(checks),
        **verdicts,
        "prior_behavior_checked": any(
            key[-1] == "equals" and observed[first, *key] != observed[second, *key]
            and observed[second, *key] == observed[final, *key] == expected
            for key, expected in checks.items()
        ),
        "new_behavior_checked": any(
            key[-1] == "index" and observed[second, *key] != observed[final, *key] == expected
            for key, expected in checks.items()
        ),
    })
writer = csv.DictWriter(sys.stdout, fieldnames=list(results[0]), lineterminator="\n")
writer.writeheader()
writer.writerows(results)
