"""Hold selected workflows/cases fixed while changing one known failure source."""

import csv
import json
from pathlib import Path

from score import ROOT, EVENT_FIELDS, decode, event_key, event_table, read_json, score_event


def navidrome():
    # Only apply this post-hoc check to the two unmodified workflows that reached migration.
    destination = ROOT / "oracle-ablation"
    destination.mkdir(exist_ok=True)
    for identifier in (2, 4):
        plan = read_json(ROOT / "predictions" / f"pred-{identifier:02}.json")
        changes = []
        kept = []
        for number, step in enumerate(plan["steps"], 1):
            if step.get("op") == "assert" and step["expr"] == "newSearch.searchResult3.song[0].albumId" and (
                step["expected"] == {"ref": "oldSearch.searchResult3.song[0].albumId"}
            ):
                changes.append({"step": number, "edit": "remove_old_album_id_equality"})
                continue
            if step.get("op") == "assert" and step["expr"] == "newSearch.searchResult3.song[0].starred" and (
                step["expected"] is True
            ):
                step = {**step, "expr": step["expr"] + " != `null`"}
                changes.append({"step": number, "edit": "check_timestamp_presence"})
            kept.append(step)
        assert len(changes) == (1 if identifier == 2 else 2)
        (destination / f"pred-{identifier:02}.json").write_text(json.dumps({"steps": kept}, indent=2) + "\n")
        (destination / f"edits-{identifier:02}.json").write_text(json.dumps(changes, indent=2) + "\n")


def eventq():
    native = event_table()
    table = []
    for entry in read_json(ROOT / "prompts.json"):
        if entry["task"] != "eventq":
            continue
        identifier = entry["id"]
        plan, issue = decode(ROOT / "raw" / f"raw-{identifier:02}.txt")
        assert not issue
        for arm in ("original", "retain_from_default", "summaries_from_reference"):
            cases = [dict(case) for case in plan["cases"]]
            for case in cases:
                key = event_key(case)
                if arm == "retain_from_default":
                    _, state, audit = native[(*key[:2], "gap"), "round10"]
                    case["open_index"], case["audit_indices"] = state, list(audit)
                elif arm == "summaries_from_reference":
                    case[EVENT_FIELDS[0]] = native[key, "round10"][0]
            table.append({"id": identifier, "generated_arm": entry["arm"], "oracle_arm": arm,
                          **score_event({"cases": cases}, native)})
    with (ROOT / "EventQ固定输入断言对照-12-06.csv").open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=table[0], lineterminator="\n")
        writer.writeheader()
        writer.writerows(table)


if __name__ == "__main__":
    navidrome()
    eventq()
