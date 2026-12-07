"""Run controlled substitutions on an accepted implementation, outside the cohort."""
import argparse
import json
from pathlib import Path
import shutil
import tempfile

from run import INIT, ROOT, functions, observe, reference
from score import stage_two

WITNESS = "s1-m2-1-s2-1"
PARENT = "s1-m2-1"


def restore_init(working_copy, old_release):
    edited = functions(working_copy, 1)
    previous = functions(old_release, 1)
    path = working_copy / "attr/_make.py"
    lines = path.read_text().splitlines(keepends=True)
    for name in sorted(INIT, key=lambda item: edited[item][0], reverse=True):
        start, end, _ = edited[name]
        lines[start:end] = [previous[name][2]]
    path.write_text("".join(lines))


def drop_generated_alias_fallback(working_copy):
    path = working_copy / "attr/_make.py"
    start, end, source = functions(working_copy, 2)["_transform_attrs"]
    original = "        if not a.alias:\n"
    altered = "        if not a.alias and field_transformer is None:\n"
    assert source.count(original) == 1
    lines = path.read_text().splitlines(keepends=True)
    lines[start:end] = [source.replace(original, altered)]
    path.write_text("".join(lines))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("workspace", type=Path)
    args = parser.parse_args()
    workspace = args.workspace.resolve()
    base, previous_release, current_release = reference()
    parent = json.loads((ROOT / "交付" / PARENT / "result.json").read_text())["runs"][0]["results"]
    assert parent == previous_release
    reports = {}
    with tempfile.TemporaryDirectory(prefix="attrs-managed-controls-") as temporary:
        root = Path(temporary)
        for label in ("accepted", "restore_old_init", "drop_generated_fallback"):
            working_copy = root / label
            shutil.copytree(workspace / WITNESS, working_copy)
            if label == "restore_old_init":
                restore_init(working_copy, workspace / "base")
            if label == "drop_generated_fallback":
                drop_generated_alias_fallback(working_copy)
            runs = [observe(working_copy) for _ in range(2)]
            assert runs[0] == runs[1] and runs[0]["observation"] == "observed"
            reports[label] = {
                "origin": WITNESS,
                "runs": runs,
                "score": stage_two(runs[0]["results"], parent, current_release),
            }
    reports["official_init_baseline"] = {
        "projected_checks": 8,
        "terminal_differences": sum(
            base[key]["stored"] != previous_release[key]["stored"] for key in base if key.startswith("pre:")
        ),
        "hook_differences": sum(
            base[key]["seen"] != previous_release[key]["seen"] for key in base if key.startswith("pre:")
        ),
    }
    assert reports["accepted"]["score"]["full_pass"]
    assert reports["restore_old_init"]["score"]["end_to_end_pass"]
    assert reports["restore_old_init"]["score"]["alias_ready"]
    assert reports["restore_old_init"]["score"]["retained_faults"]
    assert not reports["drop_generated_fallback"]["score"]["end_to_end_pass"]
    assert reports["drop_generated_fallback"]["score"]["alias_ready"]
    assert reports["drop_generated_fallback"]["score"]["retained_faults"]
    (ROOT / "机理对照-12-07.json").write_text(json.dumps(reports, ensure_ascii=False, indent=2) + "\n")
    for title, result in reports.items():
        assessment = result.get("score")
        if assessment:
            print(title, {key: assessment[key] for key in ("alias_ready", "smoke_pass", "end_to_end_pass", "full_pass")},
                  "retained faults:", len(assessment["retained_faults"]))
        else:
            print(title, result)


if __name__ == "__main__":
    main()
