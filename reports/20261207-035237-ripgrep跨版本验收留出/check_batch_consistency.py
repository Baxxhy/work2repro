"""Check batch timing expectations using each proposal's own final-line oracle."""
import collections

from score import NEW, OLD, all_checks, assertion_witness, data, vector

counts = collections.Counter()
for suite in data["suites"]:
    cases = suite["cases"]
    if len(cases) != 4:
        continue
    updated = []
    for case in cases:
        if (case is not None and case["buffer"] == "line"
                and case["early_count"] is not None and case["final_lines"] is not None):
            counts["eligible"] += 1
            line_count = len(case["final_lines"])
            if line_count != case["early_count"]:
                counts["corrected"] += 1
                new_case = dict(case, early_count=line_count)
                counts["corrected_reference_green"] += vector(new_case, all_checks(new_case))[2]
                counts["corrected_old_witness"] += (
                    line_count > 0 and assertion_witness(new_case, "early_count", OLD)
                )
                case = new_case
        updated.append(case)
    if None in updated:
        continue
    if not all(vector(case, all_checks(case))[2] for case in updated):
        continue
    if any(case["json"] and case["replace"] is not None
           and assertion_witness(case, "final_replacements", NEW) for case in updated) and any(
        case["buffer"] == "line" and (case["early_count"] or 0) > 0
        and assertion_witness(case, "early_count", OLD) for case in updated
    ):
        counts[(suite["model"], suite["arm"], "reference_green_and_independent")] += 1
print("Retrospective batch consistency", dict(counts))
