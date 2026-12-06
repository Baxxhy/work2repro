"""Score four-case plans, separating chosen states, correct assertions, and detection."""
from collections import defaultdict
import csv
from itertools import product
import json
from pathlib import Path
import sys

root = Path(sys.argv[1]).resolve()
FIELDS = {"folder", "song_count", "track_starred", "rating", "playlist_has_track", "album_star_target"}
CONTROLS = ("no_cross", "album_unstar")
GROUPS = ("direct", "scenario", "oracle", "both")


def key_of(row):
    key = row["origin"], row["seed_annotations"], row["move"]
    assert type(key[1]) is bool
    return key


def assertion(expected, observed):
    assert isinstance(expected, dict) and expected and expected.keys() <= FIELDS
    matches = []
    for field, value in expected.items():
        if field == "album_star_target":
            assert value in {"current", "previous", "none"}
            matches.append(observed["album_star_" + value])
        else:
            assert type(value) is type(observed[field])
            matches.append(value == observed[field])
    return all(matches)


def audit_native(records):
    expected = {(origin, seeded, move) for origin, seeded, move in product(
        ("fresh", "upgrade"), (False, True), ("none", "within", "cross"))}
    assert set(records) == expected
    for key, variants in records.items():
        _, seeded, move = key
        reference = variants["reference"]
        assert reference["folder"] == ("B" if move == "cross" else "A")
        assert reference["song_count"] == 1 and reference["album_id_changed"] == (move == "cross")
        assert reference["track_starred"] == reference["playlist_has_track"] == reference["album_star_current"] == seeded
        assert reference["rating"] == (4 if seeded else 0)
        assert reference["album_star_none"] == (not seeded)
        if move != "cross":
            assert set(variants) == {"reference"}
            continue
        assert set(variants) == ({"reference", *CONTROLS} if seeded else {"reference", "no_cross"})
        unchanged = variants["no_cross"]
        assert unchanged["folder"] == "A" and not unchanged["album_id_changed"]
        stable = ("song_count", "track_starred", "rating", "playlist_has_track", "album_star_current")
        assert all(reference[field] == unchanged[field] for field in stable)
        if seeded:
            lost = variants["album_unstar"]
            assert not lost["album_star_current"] and lost["album_star_none"]
            assert all(lost[field] == reference[field] for field in (
                "folder", "track_starred", "rating", "playlist_has_track", "song_count", "album_id_changed"))


def main():
    observations = defaultdict(dict)
    for row in json.loads((root / "原生结果-12-06.json").read_text()):
        variants = observations[key_of(row)]
        assert row["intervention"] not in variants
        variants[row["intervention"]] = row["observed"]
    audit_native(observations)
    outputs = []
    with (root / "逐套评分-12-06.csv").open("w", newline="") as stream:
        columns = ("run", "arm", "n", "valid_plan", "upgrade_annotated_cross", "annotated_cross",
                   "correct", "whole_plan_pass", "accepts_reference_and_rejects_both",
                   "joint_reject_on_annotated_upgrade",
                   *CONTROLS)
        writer = csv.DictWriter(stream, fieldnames=columns, lineterminator="\n")
        writer.writeheader()
        for index in range(1, 13):
            cases = json.loads((root / f"pred-{index:02}.json").read_text())["cases"]
            arm = GROUPS[(index - 1) // 3]
            summary = {"run": index, "arm": arm, "n": len(cases)}
            completed = []
            for i, case in enumerate(cases, 1):
                case_result = {"run": index, "case": i, "arm": arm, "input": case}
                outputs.append(case_result)
                try:
                    key = key_of(case)
                    variants = observations[key]
                    results = {name: assertion(case["expected"], value) for name, value in variants.items()}
                except (AssertionError, TypeError, KeyError) as error:
                    case_result["invalid"] = type(error).__name__
                    continue
                case_result["accepts"] = results
                completed.append((key, results))
            keys = {key for key, _ in completed}
            valid = 1 <= len(cases) == len(keys) <= 4
            whole = valid and all(result["reference"] for _, result in completed)
            detected = {name: any(result["reference"] and name in result and not result[name]
                                  for _, result in completed) for name in CONTROLS}
            upgrade = ("upgrade", True, "cross")
            joint_at_upgrade = any(key == upgrade and result["reference"]
                                   and all(not result[name] for name in CONTROLS)
                                   for key, result in completed)
            coverage = {name: any(name in result for _, result in completed) for name in CONTROLS}
            assert all(not detected[name] or coverage[name] for name in CONTROLS)
            writer.writerow({
                **summary, "valid_plan": int(valid), "upgrade_annotated_cross": int(("upgrade", True, "cross") in keys),
                "annotated_cross": int(any(seeded and move == "cross" for _, seeded, move in keys)),
                "correct": sum(result["reference"] for _, result in completed),
                "whole_plan_pass": int(whole),
                "accepts_reference_and_rejects_both": int(whole and all(detected.values())),
                "joint_reject_on_annotated_upgrade": int(whole and joint_at_upgrade),
                **{name: int(value) for name, value in detected.items()},
            })
    (root / "逐例评分-12-06.json").write_text(json.dumps(outputs, ensure_ascii=False, indent=2) + "\n")


if __name__ == "__main__":
    main()
