"""Separate delivery failures, state coverage and assertion accuracy."""

import argparse
import csv
import json
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parent
EVENT_REPORT = ROOT.parent / "20261206-213519-EventQ输出变更范围核验"
HISTORICAL = ROOT.parent / "20261206-225114-连续需求验收研究定题"
VARIANTS = ("reference", "no_move", "lost_album")
EVENT_VARIANTS = ("round10", "old_summary_only", "policy_rewrites_state")
EVENT_FIELDS = ("summary_total", "open_index", "audit_indices")
ANNOTATIONS = ("song_starred", "album_starred", "in_playlist", "rating")


def read_json(path):
    return json.loads(path.read_text())


def parse_raw(path):
    raw = path.read_text().strip()
    fenced = re.fullmatch(r"```(?:json)?\s*\n(.*?)\n```", raw, re.DOTALL | re.IGNORECASE)
    return json.loads(fenced[1] if fenced else raw)


def index_runs(path):
    indexed = {(r["run"], r["variant"]): r for r in read_json(path)}
    assert len(indexed) == len(read_json(path)), path
    return indexed


def annotated(state):
    return bool(state and state.get("has_one_song") and state.get("song_starred")
                and state.get("album_starred") and state.get("in_playlist") and state.get("rating", 0) > 0)


def moved(state):
    return bool(state and state.get("has_one_song") and state.get("present_in_b") and not state.get("present_in_a"))


def score_nav(identifier, plan, runs):
    if not isinstance(plan.get("steps"), list):
        return {"phase": "invalid_shape"}
    if not 1 <= len(plan["steps"]) <= 40:
        return {"phase": "step_budget", "size": len(plan["steps"])}
    reference, skipped, lost = [runs[identifier, variant] for variant in VARIANTS]
    old = annotated(reference["old_state"])
    cross = moved(reference["after_move"])
    old_values = reference["old_state"] or {}
    after_values = reference["after_move"] or {}
    preserved = bool(old and cross and all(old_values.get(key) == after_values.get(key) for key in ANNOTATIONS))
    upgraded = next((i for i, step in enumerate(plan["steps"]) if step.get("op") == "start"
                     and step.get("version") == "new"), len(plan["steps"]))
    rewrites = any(step.get("op") == "call" and step.get("name") in {"star", "setRating", "createPlaylist"}
                   for step in plan["steps"][upgraded:])
    checks = reference["assertions"]
    failed = sum(not check["passes"] for check in checks)
    reference_accept = not reference["error"] and any(check["after_move"] for check in checks) and failed == 0
    detects = []
    skipped_values, lost_values = (row["after_move"] or {} for row in (skipped, lost))
    skipped_only = (skipped_values.get("has_one_song") and skipped_values.get("present_in_a")
                    and not skipped_values.get("present_in_b")
                    and all(skipped_values.get(key) == after_values.get(key) for key in ANNOTATIONS))
    lost_only = (moved(lost_values) and lost_values.get("album_starred") is False
                 and all(lost_values.get(key) == after_values.get(key) for key in ANNOTATIONS if key != "album_starred"))
    for trial, isolated in ((skipped, skipped_only), (lost, lost_only)):
        detects.append(bool(isolated and not trial["error"] and any(
            check["after_move"] and not check["passes"] for check in trial["assertions"])))
    phase = ("execution_error" if reference["error"] else "old_state" if not old else
             "cross_library" if not cross else "state_rewritten" if rewrites else
             "fixture_preservation" if not preserved else "reference_assertions" if not reference_accept else
             "missed_control" if not all(detects) else "success")
    return {"phase": phase, "size": len(plan["steps"]), "old_state": old, "target_scene": cross,
            "reference_accept": reference_accept, "annotations_preserved": preserved,
            "writes_after_upgrade": rewrites, "assertions": len(checks), "false_assertions": failed,
            "control_1": detects[0], "control_2": detects[1],
            "error_step": (reference["error"] or {}).get("step"),
            "error_type": (reference["error"] or {}).get("type"),
            "error_operation": (reference["error"] or {}).get("operation")}


def event_key(case):
    return case["timeline"], case["warm"], case["policy"]


def event_outputs(case):
    summary, state, audit = (case[field] for field in EVENT_FIELDS)
    if type(summary) is not int or type(state) is not int or type(audit) is not list or len(audit) != 3 or any(
        type(item) is not int for item in audit
    ):
        raise ValueError("invalid result shape")
    return summary, state, tuple(audit)


def event_table():
    rows = read_json(EVENT_REPORT / "原生公开输出-12-06.json")
    indexed = {(event_key(row), row["binary"]): event_outputs(row) for row in rows}
    assert len(indexed) == len(rows)
    return indexed


def score_event(plan, native):
    try:
        cases = plan["cases"]
        keys = [event_key(case) for case in cases]
        if len(keys) != 4 or len(set(keys)) != 4 or any(type(key[1]) is not bool for key in keys):
            raise ValueError("case selection shape")
        comparisons = [[native[key, role] for role in EVENT_VARIANTS] for key in keys]
        predictions = [event_outputs(case) for case in cases]
    except (ValueError, TypeError, KeyError):
        return {"phase": "invalid_shape"}
    mismatches = [tuple(a != b for a, b in zip(obs[0], written, strict=True))
                  for obs, written in zip(comparisons, predictions, strict=True)]
    detects = [any(prediction == obs[0] and prediction != obs[column]
                   for prediction, obs in zip(predictions, comparisons, strict=True)) for column in (1, 2)]
    touched = [any(obs[0] != obs[column] for obs in comparisons) for column in (1, 2)]
    failed = sum(any(errors) for errors in mismatches)
    phase = "reference_assertions" if failed else "missed_control" if not all(detects) else "success"
    return {"phase": phase, "size": len(cases), "target_scene": all(touched),
            "reference_accept": not failed, "assertions": len(cases), "false_assertions": failed,
            "control_1": detects[0], "control_2": detects[1],
            "event_summary_errors": sum(errors[0] for errors in mismatches),
            "event_retained_errors": sum(any(errors[1:]) for errors in mismatches)}


def decode(path):
    try:
        document = parse_raw(path)
    except FileNotFoundError:
        return None, "missing_generation"
    except ValueError:
        return None, "invalid_json"
    return (document, None) if isinstance(document, dict) else (None, "invalid_shape")


def extract(raw_dir, predictions, prompt_file):
    predictions.mkdir(exist_ok=True)
    for entry in read_json(prompt_file):
        if entry["task"] != "navidrome":
            continue
        identifier = entry["id"]
        plan, phase = decode(raw_dir / f"raw-{identifier:02}.txt")
        if not phase and isinstance(plan.get("steps"), list):
            (predictions / f"pred-{identifier:02}.json").write_text(json.dumps(plan, indent=2) + "\n")


def old_records():
    runs = index_runs(HISTORICAL / "公开接口原生结果-12-06.json")
    for identifier in range(1, 13):
        arm = ("direct", "scenario", "oracle", "both")[(identifier - 1) // 3]
        document, phase = decode(HISTORICAL / "raw" / f"raw-{identifier:02}.txt")
        scores = {"phase": phase} if phase else score_nav(identifier, document, runs)
        yield {"batch": "original", "id": identifier, "task": "navidrome", "arm": arm, **scores}
    for folder, filename in (("normalized", "接口名归一原生结果-12-06.json"),
                             ("manual", "人工对照原生结果-12-06.json")):
        runs = index_runs(HISTORICAL / filename)
        for path in sorted((HISTORICAL / folder).glob("pred-*.json")):
            identifier = int(path.stem.removeprefix("pred-"))
            yield {"batch": folder, "id": identifier, "task": "navidrome", "arm": folder,
                   **score_nav(identifier, read_json(path), runs)}


def new_records(raw_dir, runs, prompt_file, batch):
    native = event_table()
    for entry in read_json(prompt_file):
        identifier = entry["id"]
        document, phase = decode(raw_dir / f"raw-{identifier:02}.txt")
        if phase:
            scores = {"phase": phase}
        elif entry["task"] == "navidrome":
            scores = score_nav(identifier, document, runs)
        else:
            scores = score_event(document, native)
        yield {"batch": batch, **{key: entry[key] for key in ("id", "task", "arm", "replica")}, **scores}


def oracle_records():
    runs = index_runs(ROOT / "Navidrome固定流程断言对照-12-06.json")
    for identifier in (2, 4):
        plan = read_json(ROOT / "oracle-ablation" / f"pred-{identifier:02}.json")
        yield {"batch": "oracle_ablation", "id": identifier, "task": "navidrome", "arm": "oracle_ablation",
               **score_nav(identifier, plan, runs)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--raw", type=Path)
    parser.add_argument("--extract", type=Path)
    parser.add_argument("--native", type=Path)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--prompt-file", type=Path, default=ROOT / "prompts.json")
    parser.add_argument("--evolution-native", type=Path)
    args = parser.parse_args()
    if args.extract:
        extract(args.raw, args.extract, args.prompt_file)
        return
    rows = list(old_records())
    if args.native:
        rows.extend(new_records(args.raw, index_runs(args.native), args.prompt_file, "matched"))
        rows.extend(oracle_records())
    if args.evolution_native:
        rows.extend(new_records(args.raw, index_runs(args.evolution_native), ROOT / "evolution-prompts.json", "evolution"))
    keys = list(dict.fromkeys(key for row in rows for key in row))
    with args.output.open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=keys, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


if __name__ == "__main__":
    main()
