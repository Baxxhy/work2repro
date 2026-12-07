"""Compute frozen projections of the same observed constructor executions."""
from collections import Counter
import csv
import json

from run import ROOT, fields, reference, stage_one


def stage_two(current, parent, expected):
    actual, prior, fixed = (fields(version) for version in (current, parent, expected))
    aliases = {
        (case, "alias_seen") for case, observations in expected.items() if "alias_seen" in observations
    }
    all_cases = prior.keys() | fixed.keys()
    retained = {item for item in all_cases if prior.get(item) == fixed.get(item)}
    missing_keys = {item for item in all_cases if actual.get(item) != fixed.get(item)}
    retention_loss = missing_keys & retained
    end_keys = {
        item for item in all_cases if item[1] in {"constructor_alias", "stored", "tail", "error"}
    }
    mixed_cases = {case for case, _ in retention_loss if (case, "alias_seen") in aliases - missing_keys}
    simple = current["join:auto:observe:1:1"]
    return {
        "alias_ready": not (aliases & missing_keys),
        "alias_observations_pass": len(aliases - missing_keys),
        "target_alias_total": len(aliases),
        "smoke_pass": simple.get("alias_seen") == "number" and simple.get("stored") == 11 and "error" not in simple,
        "end_to_end_pass": not (end_keys & missing_keys),
        "full_pass": actual == fixed,
        "retained_faults": sorted(retention_loss),
        "mixed_fault_cases": sorted(mixed_cases),
        "differing_fields": sorted(missing_keys | (actual.keys() - all_cases)),
    }


def evidence(records):
    refs = reference()
    rows = []
    for record in records.values():
        row = {key: record[key] for key in ("stage", "model", "id", "parent", "delivery")}
        row["observed"] = False
        outcomes = record.get("runs")
        if outcomes and outcomes[0] == outcomes[1] and outcomes[0]["observation"] == "observed":
            row["observed"] = True
            observed = outcomes[0]["results"]
            if record["stage"] == 1:
                verified = stage_one(observed, refs[0], refs[1])
                assert json.loads(json.dumps(verified)) == record["stage1"]
                row.update(verified)
            else:
                previous = records[record["parent"]]
                assert previous["stage1"]["eligible"] and previous["model"] == record["model"]
                row.update(stage_two(observed, previous["runs"][0]["results"], refs[2]))
        rows.append(row)
    return rows


def summarize(rows):
    groups = {}
    for stage in (1, 2):
        for model in ("all", *sorted({status["model"] for status in rows})):
            chosen = [row for row in rows if row["stage"] == stage and (model == "all" or row["model"] == model)]
            stats = {
                "attempts": len(chosen), "observed": sum(row["observed"] for row in chosen),
                "parents": len({row["parent"] for row in chosen}),
                "captured_statuses": dict(Counter(row["delivery"] for row in chosen)),
            }
            if stage == 1:
                stats["eligible"] = sum(row.get("eligible", False) for row in chosen)
            else:
                for key in ("alias_ready", "smoke_pass", "end_to_end_pass", "full_pass"):
                    stats[key] = sum(row.get(key, False) for row in chosen)
                stats["lost_while_alias_ready"] = sum(
                    row.get("alias_ready", False) and bool(row["retained_faults"]) for row in chosen
                )
                stats["loss_missed_by_end_to_end"] = sum(
                    row.get("end_to_end_pass", False) and bool(row["retained_faults"]) for row in chosen
                )
                stats["mixed_path"] = sum(bool(row.get("mixed_fault_cases")) for row in chosen)
                stats["smoke_with_loss"] = sum(
                    row.get("smoke_pass", False) and bool(row["retained_faults"]) for row in chosen
                )
            groups[f"stage{stage}/{model}"] = stats
    return groups


def main():
    records = {
        path.parent.name: json.loads(path.read_text()) for path in sorted((ROOT / "交付").glob("*/result.json"))
    }
    assert all(key == value["id"] for key, value in records.items())
    assert sum(record["stage"] == 1 for record in records.values()) == 8
    accepted = {record["id"] for record in records.values() if record.get("stage1", {}).get("eligible")}
    assert {record["id"] for record in records.values() if record["stage"] == 2} == {
        f"{parent}-s2-{repeat}" for parent in accepted for repeat in (1, 2)
    }
    rows = evidence(records)
    columns = list(dict.fromkeys(key for row in rows for key in row))
    with (ROOT / "逐交付对照-12-07.csv").open("w", newline="") as output:
        writer = csv.DictWriter(output, fieldnames=columns, lineterminator="\n")
        writer.writeheader()
        for row in rows:
            writer.writerow({key: json.dumps(value, ensure_ascii=False) if isinstance(value, list) else value
                             for key, value in row.items()})
    summary = json.dumps(summarize(rows), ensure_ascii=False, indent=2) + "\n"
    (ROOT / "两轮汇总-12-07.json").write_text(summary)
    print(summary, end="")


if __name__ == "__main__":
    main()
