"""Summarize the two prompt factors and the reference-failure signatures."""
import collections
import csv

from score import ROOT, VERSIONS, data, identity, rows

by_id = {row["id"]: row for row in data["suites"]}
summary = []
metrics = ("reference_green", "suite_rejects_both", "case_independent",
           "assertion_independent", "assertion_independent_distinct", "projection_independent")
for model in ("gpt-6-luna", "gpt-6.2-sol", "all"):
    for arm in ("standard", "separated"):
        for protocol in ("original", "explicit"):
            selected = [row for row in rows if row["arm"] == arm and row["protocol"] == protocol
                        and model in (row["model"], "all")]
            failure_fields = collections.Counter()
            for row in selected:
                for case in by_id[row["id"]]["cases"]:
                    if case is None:
                        continue
                    observation = data["replay"][VERSIONS[2]][identity(case)]
                    if observation[0] != observation[1]:
                        failure_fields["unstable"] += 1
                        continue
                    if case["early_count"] is not None:
                        failure_fields["timing_checks"] += 1
                        if case["buffer"] == "line" and case["final_lines"] is not None:
                            failure_fields["line_checks_with_final"] += 1
                            failure_fields["inconsistent_timing"] += (
                                case["early_count"] != len(case["final_lines"])
                            )
                    for field in ("final_lines", "final_replacements", "early_count"):
                        if case[field] is not None and case[field] != observation[0].get(field):
                            failure_fields[field] += 1
            summary.append({
                "model": model, "arm": arm, "protocol": protocol, "suites": len(selected),
                "proposed_cases": len(selected) * 4, "valid_cases": sum(row["schema_valid"] for row in selected),
                **{name: sum(row[name] for row in selected) for name in metrics},
                **{field: failure_fields[field] for field in
                   ("timing_checks", "line_checks_with_final", "inconsistent_timing")},
                **{f"{field}_mismatches": failure_fields[field]
                   for field in ("final_lines", "final_replacements", "early_count", "unstable")},
            })
with (ROOT / "两因素汇总.csv").open("w") as handle:
    writer = csv.DictWriter(handle, fieldnames=summary[0].keys(), lineterminator="\n")
    writer.writeheader()
    writer.writerows(summary)

blocks = collections.defaultdict(dict)
for row in rows:
    blocks[(row["model"], row["repeat"])][(row["arm"], row["protocol"])] = row
for metric in ("assertion_independent", "case_independent"):
    for arm in ("standard", "separated"):
        delta = [block[(arm, "explicit")][metric] - block[(arm, "original")][metric]
                 for block in blocks.values()]
        print(metric, arm, "explicit vs original", collections.Counter(delta))
    for protocol in ("original", "explicit"):
        delta = [block[("separated", protocol)][metric] - block[("standard", protocol)][metric]
                 for block in blocks.values()]
        print(metric, protocol, "separated vs standard", collections.Counter(delta))
