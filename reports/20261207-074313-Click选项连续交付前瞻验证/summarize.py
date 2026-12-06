"""Verify the cohort records and recount candidate losses without running a model."""
from collections import Counter
import csv
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
REQUIREMENTS = json.loads((ROOT / "requirements.json").read_text())
BASE = json.loads((ROOT / "官方8.3.2观测-12-07.json").read_text())
REFERENCE = json.loads((ROOT / "官方8.3.3观测-12-07.json").read_text())


def load_records():
    paths = sorted((ROOT / "交付").glob("*/result.json"))
    records = {}
    for path in paths:
        record = json.loads(path.read_text())
        assert path.parent.name == record["id"]
        assert record["id"] not in records
        records[record["id"]] = record
    return records



def prompt_components(observed, expected, key):
    label = "computed" if key == "prompt_label_callable" else "recommended"
    expected_lines = expected["stdout"].splitlines()
    lines = observed["stdout"].splitlines()
    expected_prompts = sum(line.startswith("Count ") for line in expected_lines)
    prompts = [line for line in lines if line.startswith("Count ")]
    label_shown = (
        len(prompts) == expected_prompts
        and all(label in line.partition(":")[0] for line in prompts)
    )
    value_preserved = observed["exit"] == 0 and bool(lines) and lines[-1] == expected_lines[-1]
    retry_preserved = sum(line.startswith("Error:") for line in lines) == sum(
        line.startswith("Error:") for line in expected_lines
    )
    return label_shown, value_preserved and retry_preserved


def recount(records):
    rows = []
    for identifier, record in records.items():
        stage = record["stage"]
        arm = "stage1" if stage == 1 else ("wider" if identifier.endswith("-wide") else "restricted")
        parent = "base" if stage == 1 else identifier.rsplit("-wide" if arm == "wider" else "-s2-", 1)[0]
        if stage == 2:
            assert records[parent]["verdict"]["all_obligation_pass"]
            assert records[parent]["model"] == record["model"]
        row = {"id": identifier, "stage": stage, "arm": arm, "model": record["model"], "parent": parent,
               "delivery": record["delivery"], "status": "unresolved"}
        recorded = record.get("verdict", {})
        if recorded.get("status") == "observed":
            run, repeat = record["runs"]
            assert run == repeat
            current = run["results"]
            prior = BASE if stage == 1 else records[parent]["runs"][0]["results"]
            new = set(REQUIREMENTS[str(stage)]["new"])
            assert set(recorded["new_pass"]) <= new
            new_pass = sorted(key for key in new if current[key] == REFERENCE[key])
            old = set(current).difference(new)
            if stage == 1:
                old.difference_update(REQUIREMENTS["2"]["new"])
            regressions = sorted(key for key in old if current[key] != prior[key])
            assert new_pass == sorted(recorded["new_pass"])
            assert regressions == recorded["old_loss"]
            scope = new | old
            expected = {key: (REFERENCE if key in new else prior)[key] for key in scope}
            before_count = sum(prior[key] == expected[key] for key in scope)
            after_count = sum(current[key] == expected[key] for key in scope)
            row.update({
                "status": "observed", "new_selected": len(new), "new_pass": len(new_pass),
                "old_selected": len(old), "losses": len(regressions), "loss_keys": "|".join(regressions),
                "all_new": len(new_pass) == len(new), "all_pass": recorded["all_obligation_pass"],
                "scope_pass_before": before_count, "scope_pass_after": after_count,
                "whole_scope_alert": after_count < before_count,
                "whole_official_reference_pass": current == REFERENCE,
            })
            if stage == 2:
                components = {key: prompt_components(current[key], REFERENCE[key], key) for key in sorted(new)}
                prior_components = {key: prompt_components(prior[key], REFERENCE[key], key) for key in components}
                prompt_value_losses = [
                    key for key, (_, value) in components.items() if prior_components[key][1] and not value
                ]
                row.update({
                    "labels_on_all_prompts": all(label for label, _ in components.values()),
                    "values_and_retries_on_all_prompts": all(value for _, value in components.values()),
                    "semantic_new_all_pass": all(label and value for label, value in components.values()),
                    "prompt_value_loss_keys": "|".join(prompt_value_losses),
                    "typed_smoke_pass": all(components["prompt_label_typed"]),
                    "typed_smoke_missed_value_loss": all(components["prompt_label_typed"]) and bool(prompt_value_losses),
                })
        rows.append(row)
    return rows


def summaries(rows):
    groups = {}
    for arm in ("stage1", "restricted", "wider"):
        for name in ("all", *sorted(set(row["model"] for row in rows))):
            chosen = [row for row in rows if row["arm"] == arm and (name == "all" or row["model"] == name)]
            observed = [row for row in chosen if row["status"] == "observed"]
            progressive = [row for row in observed if row["all_new"]]
            regressions = [row for row in progressive if row["losses"]]
            groups[f"{arm}/{name}"] = {
                "attempts": len(chosen), "parents": len({row["parent"] for row in chosen}),
                "delivery_status": dict(Counter(row["delivery"] for row in chosen)),
                "observed": len(observed), "new_pass": len(progressive),
                "all_pass": sum(row["all_pass"] for row in observed),
                "new_pass_with_old_loss": len(regressions),
                "regression_missed_by_whole_scope": sum(not row["whole_scope_alert"] for row in regressions),
                "whole_official_reference_pass": sum(row["whole_official_reference_pass"] for row in progressive),
                "semantic_new_all_pass": sum(row.get("semantic_new_all_pass", False) for row in observed),
                "semantic_new_all_pass_with_old_loss": sum(
                    row.get("semantic_new_all_pass", False) and bool(row["losses"]) for row in observed
                ),
                "prompt_value_loss": sum(bool(row.get("prompt_value_loss_keys")) for row in observed),
                "typed_smoke_pass": sum(row.get("typed_smoke_pass", False) for row in observed),
                "typed_smoke_missed_value_loss": sum(
                    row.get("typed_smoke_missed_value_loss", False) for row in observed
                ),
            }
    return groups


def main():
    records = load_records()
    assert len([record for record in records.values() if record["stage"] == 1]) == 8
    expected = {f"{record['id']}-s2-{repeat}" for record in records.values()
                if record["stage"] == 1 and record.get("verdict", {}).get("all_obligation_pass")
                for repeat in (1, 2)}
    wide = {f"{record['id']}-wide" for record in records.values()
            if record["stage"] == 1 and record.get("verdict", {}).get("all_obligation_pass")}
    assert {record["id"] for record in records.values() if record["stage"] == 2} == expected | wide
    rows = recount(records)
    with (ROOT / "逐交付义务对照-12-07.csv").open("w", newline="") as output:
        writer = csv.DictWriter(output, fieldnames=list(dict.fromkeys(key for row in rows for key in row)), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    output = json.dumps(summaries(rows), ensure_ascii=False, indent=2) + "\n"
    (ROOT / "两轮结果-12-07.json").write_text(output)
    print(output, end="")


if __name__ == "__main__":
    main()
