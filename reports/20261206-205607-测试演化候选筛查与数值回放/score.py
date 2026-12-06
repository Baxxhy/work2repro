"""Score generated checks against the exact three-version Java trace."""
import csv
import json
import sys
from pathlib import Path

root = Path(__file__).resolve().parent
with (root / "三版本行为回放-12-06.csv").open() as stream:
    rows = list(csv.DictReader(stream))

observed = {}
for row in rows:
    version = row["revision"][:7]
    for api, column in (("equals", "equals"), ("equalsIeee754", "ieee_equals")):
        observed[version, row["type"], row["scenario"], api] = row[column]

versions = ("852ac0e", "5c6da03", "33c5fa5")
conditions = ("latest", "latest", "history", "history", "consolidated", "consolidated")
results = []
for index, condition in enumerate(conditions, 1):
    case_path = root / f"pred-{index:02}.json"
    cases = json.loads(case_path.read_text())["cases"]
    keys = [(c["type"], c["scenario"], c["api"]) for c in cases]
    assert len(keys) == len(set(keys)) == 6
    assert all(type(c["expect"]) is bool for c in cases)
    checks = {key: str(c["expect"]).lower() for key, c in zip(keys, cases)}
    version_results = {
        v: sum(observed[(v, *key)] == expected for key, expected in checks.items())
        for v in versions
    }
    paired = {}
    for type_name in ("S1Point", "S2Point"):
        paired[type_name] = any(
            checks.get((type_name, scenario, "equals")) == "true"
            and checks.get((type_name, scenario, "equalsIeee754")) == "false"
            for scenario in ("same_object_nan", "distinct_objects_nan")
        )
    results.append({
        "run": index,
        "condition": condition,
        "checks": len(checks),
        **version_results,
        "restored_equals_has_witness": any(
            observed[versions[0], *key] == expected
            and observed[versions[1], *key] != expected
            and observed[versions[2], *key] == expected
            for key, expected in checks.items()
        ),
        "new_ieee_has_nan_witness": any(
            key[2] == "equalsIeee754"
            and key[1] in ("same_object_nan", "distinct_objects_nan")
            and expected == "false"
            for key, expected in checks.items()
        ),
        "paired_api_behavior_s1": paired["S1Point"],
        "paired_api_behavior_s2": paired["S2Point"],
    })

writer = csv.DictWriter(sys.stdout, fieldnames=list(results[0]), lineterminator="\n")
writer.writeheader()
writer.writerows(results)
