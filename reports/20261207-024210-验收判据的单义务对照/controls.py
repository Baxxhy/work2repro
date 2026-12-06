"""Build and calibrate obligation-specific controls from the frozen ordinary release replays."""
from collections import Counter
import csv
from itertools import combinations
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SOURCE = ROOT.parent / "20261207-023429-新增功能通过时的真实回归"
HISTORY = {
    "django": ("Django-5.1.8.json", "Django-5.2.json", "Django-5.2.1.json"),
    "pydantic": ("Pydantic-2.11.10.json", "Pydantic-2.12.0.json", "Pydantic-2.12.4.json"),
}
COLUMNS = {
    "fields": (("alpha", "beta"), ("beta", "alpha")),
    "repeat_field": (("alpha", "alpha"), ("beta", "beta")),
    "mixed_front": (("stamp", "alpha"), ("beta", "stamp")),
    "mixed_back": (("alpha", "stamp"), ("stamp", "beta")),
    "mixed_repeat": (("stamp", "alpha", "alpha"), ("beta", "stamp", "stamp")),
    "repeat_annotation": (("stamp", "alpha", "stamp"), ("beta", "stamp", "beta")),
}
VALUES = ({"alpha": 11, "beta": 29, "stamp": 101}, {"alpha": 13, "beta": 41, "stamp": 201})
CONTROLS = ("new_general", "retain_general", "new_separate_path", "retain_separate_path")


def key(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":"))


def history(task):
    versions = []
    for name in HISTORY[task]:
        rows = json.loads((SOURCE / name).read_text())["rows"]
        versions.append({key(row["input"]): row for row in rows})
    assert versions[0].keys() == versions[1].keys() == versions[2].keys()
    return versions


def project_rows(cols_left, cols_right, single):
    return {"success": True,
            "rows": sorted([[VAL[col] for col in cols] for VAL, cols in zip(VALUES[:1] if single else VALUES,
                                                                        (cols_left,) if single else (cols_left, cols_right),
                                                                        strict=True)])}


def django_controls(inp, early, mid, correct):
    left, right = COLUMNS[inp["order"]]
    single = inp["join"] == "single"
    assert project_rows(left, right, single) == correct
    reorder = correct
    if not single:
        physical_left = sorted(range(len(left)), key=lambda i: left[i] == "stamp")
        physical_right = sorted(range(len(right)), key=lambda i: right[i] == "stamp")
        restored_right = tuple(right[physical_right[physical_left.index(i)]] for i in range(len(right)))
        reorder = project_rows(left, restored_right, False)
    no_repeats = all(len(projection) == len(set(projection)) for projection in (left, right))
    collapsed = project_rows(tuple(dict.fromkeys(left)), tuple(dict.fromkeys(right)), single)
    assert collapsed == mid
    if early["success"]:
        assert reorder == early
    return (reorder, collapsed, reorder if no_repeats else correct, collapsed if single else correct)


def pydantic_controls(inp, early, mid, correct, final_table):
    no_policy = final_table[key({**inp, "omit_zero": False})]["observed"]
    has_error = inp["kind"] != "text" and inp["duck"]
    assert early == no_policy
    if has_error:
        assert mid == {"success": False, "result": None, "error": "PydanticSerializationError"}
    else:
        assert mid == correct
    retained_error = mid if has_error else correct
    return (no_policy, retained_error, no_policy if not inp["duck"] else correct,
            retained_error if not inp["omit_zero"] else correct)


def build():
    cases = {}
    for task in HISTORY:
        early, mid, final = history(task)
        table = {}
        for key_id, row in final.items():
            assert row["expected"] == row["observed"]
            ref = row["observed"]
            args = (row["input"], early[key_id]["observed"], mid[key_id]["observed"], ref)
            variant = django_controls(*args) if task == "django" else pydantic_controls(*args, final)
            table[key_id] = {"input": row["input"], "expected": ref, **dict(zip(CONTROLS, variant, strict=True))}
        cases[task] = table
    return cases


def main():
    tables = build()
    (ROOT / "单义务控件及合规输出-12-07.json").write_text(json.dumps(tables, indent=2) + "\n")
    with (ROOT / "四例集合的对照检出-12-07.csv").open("w", newline="") as handle:
        writer = csv.writer(handle, lineterminator="\n")
        writer.writerow(("project", "inputs", *CONTROLS, "four_case_sets", "detect_both_general",
                         "detect_both_separate_paths", "detect_general_but_miss_separate_path"))
        for task, table in tables.items():
            masks = [tuple(row[name] != row["expected"] for name in CONTROLS) for row in table.values()]
            sets = Counter()
            for items in combinations(masks, 4):
                checked = [any(outcomes) for outcomes in zip(*items, strict=True)]
                sets["total"] += 1
                sets["general"] += all(checked[:2])
                sets["separate"] += all(checked[2:])
                sets["general_only"] += all(checked[:2]) and not all(checked[2:])
            writer.writerow((task, len(table), *(sum(col) for col in zip(*masks, strict=True)),
                             sets["total"], sets["general"], sets["separate"], sets["general_only"]))


if __name__ == "__main__":
    main()
