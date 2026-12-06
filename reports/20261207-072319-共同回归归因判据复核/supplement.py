"""Apply repeated-evidence policy after completing all four planned extra runtime checks."""
import csv
import json
from pathlib import Path
import sys
from collections import Counter


TARGETS = {
    "JobForge": ("jobforge-dag-runner", "round2", "round3"),
    "mlreport": ("ml-eval-report-engine", "round1", "round2"),
    "MiniCC": ("minicc-compiler-evolution", "round6_clean", "round7_incremental"),
    "NumeriForge": ("numeriforge-reproducibility-migration", "round2", "round3"),
}


def main(root):
    with (root / "二十二交付代表义务对照-12-07.csv").open() as f:
        rows = list(csv.DictReader(f))
    supplement = json.loads((root / "四例补充逐次复跑-12-07.json").read_text())["results"]
    assert sum(len(v["runs"]) for family in supplement.values() for v in family.values()) == 27
    for result in rows:
        result.update(added_before=0, added_after=0, repeated_after_supplement=result["comparable_repeated"])
    for kind, (task, early, late) in TARGETS.items():
        matches = [r for r in rows if r["task"] == task and r["explanation"] == "regression"
                   and r["comparable_replay"] == "regression" and r["comparable_repeated"] == "unresolved"]
        row, = matches
        values = [[x["passed"] for x in supplement[kind][version]["runs"]] for version in (early, late)]
        assert values == [[True] * 3, [False] * 3]
        row["added_before"], row["added_after"] = map(len, values)
        row["repeated_after_supplement"] = "regression"
    assert all(v["passed"] for v in supplement["MiniCC"]["round7_clean"]["runs"])
    output = {label: dict(Counter(r["repeated_after_supplement"] for r in rows if r["explanation"] == label))
              for label in ("regression", "other_mechanism", "no_flip_on_probes")}
    assert output == {"regression": {"regression": 13},
                      "other_mechanism": {"no_flip": 4, "unresolved": 2},
                      "no_flip_on_probes": {"no_flip": 3}}
    with (root / "补测后逐交付判定-12-07.csv").open("w") as f:
        writer = csv.DictWriter(f, list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    (root / "补测后计数-12-07.json").write_text(json.dumps(output, indent=2) + "\n")
    print("All four supplemented witnesses agreed across 3 runs per version; MiniCC clean control stayed green.")
    print(json.dumps(output))


if __name__ == "__main__":
    main(Path(sys.argv[1]))
