"""Freeze equal-information tests of direct revision and change-impact guidance."""

import argparse
import json
from pathlib import Path

from prepare import CARDS, ROOT
from score import event_table, HISTORICAL, read_json


def old_suites():
    previous = read_json(HISTORICAL / "manual/pred-91.json")["steps"][:7]
    previous.extend([
        {"op": "call", "name": "getStarred2", "params": {}, "save": "existing_favorites"},
        {"op": "assert", "expr": "length(existing_favorites.starred2.song)", "expected": 1},
        {"op": "assert", "expr": "length(existing_favorites.starred2.album)", "expected": 1},
        {"op": "call", "name": "search3", "params": {"query": "Acceptance Tone"}, "save": "rated"},
        {"op": "assert", "expr": "rated.searchResult3.song[0].userRating", "expected": 4},
    ])
    native = event_table()
    eventq = []
    for timeline, warm in (("flat", False), ("coincident", True)):
        summary, state, audit = native[(timeline, warm, "gap"), "round10"]
        eventq.append({"timeline": timeline, "warm": warm, "policy": "gap", "summary_total": summary,
                       "open_index": state, "audit_indices": list(audit)})
    return {"navidrome": {"steps": previous}, "eventq": {"cases": eventq}}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    previous = old_suites()
    base = {row["task"]: row["prompt"] for row in read_json(ROOT / "prompts.json") if row["arm"] == "plain"}
    records = []
    for task, prompt in base.items():
        common = (prompt + "\n\n" + CARDS[task] + "\n\n" +
                  "Here is an earlier passing acceptance fragment. Use it while revising the acceptance test for the current requirements. The original output shape and budget still apply. Return only the revised JSON.\n"
                  + json.dumps(previous[task], ensure_ascii=False))
        for replica in range(1, 4):
            for arm in ("direct_revision", "impact_revision"):
                extra = ""
                if arm == "impact_revision":
                    extra = ("\n\nFirst reason through which rules were added or changed, which old obligations remain, "
                             "and how the change propagates from a rule to the affected business scenario and then its checks. "
                             "Reuse compatible preparations and checks. For affected checks, separate what may change from "
                             "what must still hold, and update the test accordingly. Return only the revised JSON.")
                records.append({"id": 21 + len(records), "task": task, "replica": replica, "arm": arm,
                                "prompt": common + extra})
    args.output.write_text(json.dumps(records, ensure_ascii=False, indent=2) + "\n")


if __name__ == "__main__":
    main()
