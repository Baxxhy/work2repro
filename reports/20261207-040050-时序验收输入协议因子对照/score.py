"""Score new and retained obligations at suite, case, and assertion levels."""
import csv
import json
from pathlib import Path

from replay import CHECKS, VERSIONS, identity, projection

ROOT = Path(__file__).resolve().parent
data = json.loads((ROOT / "逐项重放.json").read_text())


def observed(case):
    rows = [data["replay"][version][identity(case)] for version in VERSIONS]
    return [first if first == second else {} for first, second in rows]


def vector(case, checks):
    return [row.get("exit") in (0, 1)
            and all(row.get(key) == case[key] for key in checks) for row in observed(case)]


def assertion_witness(case, key, expected):
    return case[key] is not None and vector(case, [key]) == expected


def all_checks(case):
    return [key for key in CHECKS if case[key] is not None]


NEW = [False, True, True]
OLD = [True, False, True]


def score(suite):
    indexed = [(i, case) for i, case in enumerate(suite["cases"], 1) if case is not None]
    cases = [case for _, case in indexed]
    vectors = [vector(case, all_checks(case)) for case in cases]
    reference_green = len(cases) == 4 and all(row[2] for row in vectors)
    native_new = [i for i, case in indexed if case["json"]
                  and case["replace"] is not None
                  and assertion_witness(case, "final_replacements", NEW)]
    native_old = [i for i, case in indexed if case["buffer"] == "line"
                  and (case["early_count"] or 0) > 0 and assertion_witness(case, "early_count", OLD)]
    projected = [(i, new_case) for i, case in indexed
                 if (new_case := projection(case)) is not None]
    projected_old = [i for i, case in projected if assertion_witness(case, "early_count", OLD)]
    unstable = [i for i, case in indexed if any(not row for row in observed(case))]
    return {
        "id": suite["id"], "model": suite["model"], "repeat": suite["repeat"], "arm": suite["arm"],
        "protocol": suite["protocol"],
        "schema_valid": len(cases), "reference_green": reference_green,
        "suite_rejects_both": reference_green and all(any(not row[i] for row in vectors) for i in (0, 1)),
        "case_independent": reference_green and NEW in vectors and OLD in vectors,
        "assertion_independent": reference_green and bool(native_new and native_old),
        "assertion_independent_distinct": reference_green and any(i != j for i in native_new for j in native_old),
        "projection_independent": reference_green and bool(native_new and (native_old or projected_old)),
        "projection_candidates": len(projected),
        "new_origins": native_new, "old_origins": native_old,
        "projected_old_origins": projected_old, "unstable": unstable,
        "vectors": vectors,
    }


rows = [score(suite) for suite in data["suites"]]
with (ROOT / "分组计分.csv").open("w") as handle:
    writer = csv.DictWriter(handle, fieldnames=rows[0].keys(), lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
for name, case in data["controls"].items():
    print(name, vector(case, all_checks(case)),
          [(row.get("final_lines"), row.get("final_replacements"), row.get("early_count"))
           for row in observed(case)])
for model in tuple(dict.fromkeys(row["model"] for row in rows)) + ("all",):
    for arm in ("standard", "separated"):
        selected = [row for row in rows if row["arm"] == arm and model in (row["model"], "all")]
        counts = {key: sum(row[key] for row in selected)
                  for key, value in selected[0].items() if type(value) in (int, bool)
                  and key not in ("id", "repeat")}
        counts["unstable"] = sum(len(row["unstable"]) for row in selected)
        print(model, arm, len(selected), counts)
print("Old witness added by projection",
      [row["id"] for row in rows if row["projection_independent"] and not row["assertion_independent"]])
print("Case-level witness added via assertion decomposition",
      [row["id"] for row in rows if row["assertion_independent"] and not row["case_independent"]])
