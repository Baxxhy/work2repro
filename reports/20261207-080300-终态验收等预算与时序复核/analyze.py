"""Audit observable obligations on fixed inputs and score cross-project witnesses."""
import argparse
from collections import Counter, defaultdict
import csv
import json
from pathlib import Path
from statistics import median, quantiles
import subprocess

ROOT = Path(__file__).resolve().parent
RG_SHA = "e4f7a3a13b49644deb98331686e8ac9e138c4f36"
RG_DIR = "20261207-035237-ripgrep跨版本验收留出"
CLICK_SHA = "4c04760434fced3dd809a2bfdc19e12efe4a44b1"
CLICK_DIR = "20261207-074313-Click选项连续交付前瞻验证"
ATTRS_SHA = "b71e8061a252a7ed6f0074925127a039111ca9f7"
ATTRS_DIR = "20261207-075355-attrs连续交付的组合义务验证"
VERSIONS = ("14.1.1", "15.0.0", "15.1.0")
WINDOWS = (150, 400, 750)
PROJECTION = ("exit", "final_lines", "final_replacements")
OBSERVATION = (*PROJECTION, "early_count")


def load_source(repository, sha, directory, filename):
    return subprocess.check_output(
        ["git", "-C", str(repository), "show", f"{sha}:reports/{directory}/{filename}"],
        text=True,
    )


def project(observation, keys):
    return tuple(observation.get(key) for key in keys)


def paired_runs(new):
    grouped = defaultdict(dict)
    for row in new:
        key = (row["window_ms"], row["case"], row["version"])
        assert row["repeat"] not in grouped[key]
        grouped[key][row["repeat"]] = row
    for repeats in grouped.values():
        assert set(repeats) == {1, 2}
    return grouped


def window_rows(new, historical):
    grouped = paired_runs(new)
    assert set(grouped) == {
        (window, case, version) for window in WINDOWS for case in historical[VERSIONS[0]]
        for version in VERSIONS
    }
    results = []
    for window in WINDOWS:
        for index, case in enumerate(sorted(historical[VERSIONS[0]]), 1):
            configuration = json.loads(case)
            repeat_sets = [grouped[window, case, version] for version in VERSIONS]
            stable = all(project(r[1], OBSERVATION) == project(r[2], OBSERVATION) for r in repeat_sets)
            valid = all(row.get("exit") in (0, 1) and all(key in row for key in OBSERVATION)
                        for r in repeat_sets for row in r.values())
            record = {
                "window_ms": window, "input_id": f"RG-{index:03}", "input": case,
                "line_buffer": configuration["buffer"] == "line",
                "replacement_requested": configuration["json"] and configuration["replace"] is not None,
                "stable": stable, "valid": valid,
            }
            if not (stable and valid):
                results.append(record)
                continue
            before, middle, fixed = (r[1] for r in repeat_sets)
            before_lines = before["final_lines"]
            final_match_unchanged = project(before, ("exit", "final_lines")) == (
                project(middle, ("exit", "final_lines"))) == project(fixed, ("exit", "final_lines"))
            all_early_at_boundary = (
                len(before_lines) > 0 and before["early_count"] == len(before_lines) == fixed["early_count"]
            )
            eligible = record["line_buffer"] and final_match_unchanged and all_early_at_boundary
            loss = bool(eligible and middle["early_count"] < len(before_lines))
            same_terminal = project(before, PROJECTION) == project(middle, PROJECTION)
            # Compare the actual regression version to the version that repairs it.
            same_terminal_as_fixed = project(middle, PROJECTION) == project(fixed, PROJECTION)
            new_pass = bool(record["replacement_requested"]
                            and before["final_replacements"] == []
                            and middle["final_replacements"] == fixed["final_replacements"] != [])
            record.update({
                "eligible_for_line_delivery": eligible, "timing_loss": loss, "unchanged_terminal": same_terminal,
                "unchanged_terminal_against_repair": same_terminal_as_fixed,
                "feature_pass": new_pass,
                "no_final_match": not before_lines,
                "early_before": before["early_count"], "early_middle": middle["early_count"],
                "early_fixed": fixed["early_count"],
                "same_as_original_window": all(
                    project(row, OBSERVATION) == project(historical[version][case][0], OBSERVATION)
                    for version, r in zip(VERSIONS, repeat_sets) for row in r.values()
                ),
            })
            results.append(record)
    return results


def summarize_windows(rows, runs):
    summary = {}
    for window in WINDOWS:
        selected = [row for row in rows if row["window_ms"] == window]
        valid = [row for row in selected if row["stable"] and row["valid"]]
        timing_loss = [row for row in valid if row["timing_loss"]]
        measured = [row["elapsed_ms"] for row in runs if row["window_ms"] == window and "elapsed_ms" in row]
        summary[str(window)] = {
            "inputs": len(selected), "stable_and_valid": len(valid),
            "line_buffer": sum(row["line_buffer"] for row in selected),
            "old_obligation_eligible": sum(row["eligible_for_line_delivery"] for row in valid),
            "timing_loss": len(timing_loss),
            "invisible_under_terminal_from_prior": sum(row["unchanged_terminal"] for row in timing_loss),
            "invisible_under_terminal_against_repair": sum(row["unchanged_terminal_against_repair"] for row in timing_loss),
            "old_loss_with_new_feature_pass": sum(row["feature_pass"] for row in timing_loss),
            "default_buffer_with_early_output": sum(
                max(row["early_before"], row["early_middle"], row["early_fixed"]) > 0 for row in valid
                if not row["line_buffer"]
            ),
            "no_match_with_early_output": sum(
                max(row["early_before"], row["early_middle"], row["early_fixed"]) > 0 for row in valid
                if row["no_final_match"]
            ),
            "identical_to_archived_observation": sum(row["same_as_original_window"] for row in valid),
            "executions": len(measured),
            "median_elapsed_ms": round(median(measured), 2),
            "p95_elapsed_ms": round(quantiles(measured, n=100)[94], 2),
        }
    losses = {
        str(window): [row["input_id"] for row in rows if row["window_ms"] == window and row.get("timing_loss")]
        for window in WINDOWS
    }
    summary["loss_identity_invariant"] = all(group == losses["750"] for group in losses.values())
    return summary


def click_projection(repository):
    data = list(csv.DictReader(load_source(
        repository, CLICK_SHA, CLICK_DIR, "逐交付义务对照-12-07.csv"
    ).splitlines()))
    stage2 = [row for row in data if row["stage"] == "2"]
    valid = [row for row in stage2 if row["status"] == "observed"]
    misses = [row for row in valid if row["typed_smoke_missed_value_loss"] == "True"]
    for row in misses:
        source = json.loads(load_source(repository, CLICK_SHA, CLICK_DIR, f"交付/{row['id']}/result.json"))
        parent = json.loads(load_source(repository, CLICK_SHA, CLICK_DIR, f"交付/{row['parent']}/result.json"))
        after = source["runs"][0]["results"]
        before = parent["runs"][0]["results"]
        assert source["runs"][0] == source["runs"][1] and parent["runs"][0] == parent["runs"][1]
        assert after["prompt_label_typed"]["exit"] == before["prompt_label_typed"]["exit"] == 0
        assert "recommended" in after["prompt_label_typed"]["stdout"]
        assert '"int", "PROMPT"' in after["prompt_label_typed"]["stdout"]
        for key in row["prompt_value_loss_keys"].split("|"):
            assert before[key]["exit"] == 0 and after[key]["exit"] != 0
    return {
        "attempts": len(stage2), "stable_and_valid": len(valid),
        "typed_smoke_pass": sum(row["typed_smoke_pass"] == "True" for row in valid),
        "smoke_missed_retained_value_loss": len(misses),
        "misses_distinct_parents": len({row["parent"] for row in misses}),
        "strict_new_pass": sum(row["all_new"] == "True" for row in valid),
        "semantic_new_pass": sum(row["semantic_new_all_pass"] == "True" for row in valid),
        "witnesses": [row["id"] for row in misses],
    }


def attrs_projection(repository):
    def read(name):
        return json.loads(load_source(repository, ATTRS_SHA, ATTRS_DIR, name))
    before = read("官方25.3.0观测-12-07.json")
    after = read("官方25.4.0观测-12-07.json")
    terminal_keys = ("error", "constructor_alias", "stored", "tail")
    assert set(before) == set(after)
    assert len(before) == 40
    differences = [
        key for key in sorted(before)
        if project(before[key], ("seen", "events")) != project(after[key], ("seen", "events"))
    ]
    assert all(project(before[key], terminal_keys) == project(after[key], terminal_keys)
               for key in before)
    controls = read("机理对照-12-07.json")
    natural = read("两轮汇总-12-07.json")["stage2/all"]
    return {
        "historical_inputs": len(before), "terminal_collisions_for_hook_change": len(differences),
        "standalone_hook_change": sum(key.startswith("pre:") for key in differences),
        "composed_hook_change": sum(key.startswith("join:") for key in differences),
        "agent_stage_two_attempts": natural["attempts"], "agent_stage_two_observed": natural["observed"],
        "agent_stage_two_mixed_path": natural["mixed_path"],
        "controlled_restore_previous_init_terminal_pass": controls["restore_old_init"]["score"]["end_to_end_pass"],
        "controlled_restore_previous_init_full_pass": controls["restore_old_init"]["score"]["full_pass"],
        "witnesses": differences,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("repository", type=Path)
    args = parser.parse_args()
    old = json.loads(load_source(args.repository, RG_SHA, RG_DIR, "逐项重放.json"))["replay"]
    new = json.loads((ROOT / "时序窗口逐次原生复跑-12-07.json").read_text())
    assert len(new) == 1674
    rows = window_rows(new, old)
    columns = list(dict.fromkeys(key for row in rows for key in row))
    with (ROOT / "同输入逐对投影-12-07.csv").open("w", newline="") as output:
        writer = csv.DictWriter(output, fieldnames=columns, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    report = {
        "ripgrep": summarize_windows(rows, new),
        "click": click_projection(args.repository),
        "attrs": attrs_projection(args.repository),
    }
    text = json.dumps(report, ensure_ascii=False, indent=2) + "\n"
    (ROOT / "等输入验收对照-12-07.json").write_text(text)
    print(text, end="")


if __name__ == "__main__":
    main()
