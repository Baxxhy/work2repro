"""Compare four verification rules on archived observations and capture controls."""
import argparse
from collections import Counter, defaultdict
import csv
import hashlib
import json
import math
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parent
CONDITIONS = ("observed", "same_good", "prior_missing", "current_missing",
              "prior_launch_failure", "current_launch_failure", "prior_unreadable",
              "current_unreadable")
RULES = ("A_content", "B_capture", "C_minimum_shape", "D_success_shape")


def source(base, pattern, used):
    matches = list(base.glob(pattern))
    assert len(matches) == 1, (pattern, matches)
    file = matches[0]
    used[str(file.relative_to(base))] = hashlib.sha256(file.read_bytes()).hexdigest()
    return json.loads(file.read_text())


def nested_kind(value, expected):
    """Model a stronger guard that incorporates the expected output shape."""
    if isinstance(expected, dict):
        return (isinstance(value, dict) and value.keys() == expected.keys()
                and all(value[k] == expected[k] for k in ("success", "exit") if k in expected)
                and all(nested_kind(value[k], v) for k, v in expected.items()))
    if isinstance(expected, list):
        return (isinstance(value, list) and len(value) == len(expected)
                and all(nested_kind(a, b) for a, b in zip(value, expected, strict=True)))
    return type(value) is type(expected)


def minimal_shape(group, value):
    if group in ("Django", "Pydantic"):
        return isinstance(value, dict) and type(value.get("success")) is bool
    if group == "JobForge":
        return isinstance(value, dict)
    if group == "mlreport":
        return type(value) in (int, float) and math.isfinite(value)
    if group == "Ruff":
        return (isinstance(value, list) and len(value) == 2
                and all(isinstance(x, dict) and type(x.get("exit")) is int
                        and isinstance(x.get("stdout"), str) for x in value))
    if group == "ripgrep":
        return (isinstance(value, list) and len(value) == 3
                and all(isinstance(batch, list) and all(isinstance(x, str) for x in batch)
                        for batch in value))
    return isinstance(value, list) and all(type(value) is int for value in value)


def accepted(group, value, expected):
    if group == "Ruff":
        if not minimal_shape(group, value):
            return value is None
        first, second = value
        return (first["exit"] == second["exit"] == 0
                and first["stdout"] == second["stdout"])
    return value == expected


def rank(group, pair, expected, rule):
    older, newer = pair
    if rule != RULES[0] and not all(side["capture"] for side in pair):
        return "unresolved_capture"
    if rule in RULES[2:] and not all(minimal_shape(group, side["value"]) for side in pair):
        return "unresolved_shape"
    if rule == RULES[3] and not all(nested_kind(side["value"], expected) for side in pair):
        return "unresolved_success_shape"
    if not accepted(group, older["value"], expected):
        return "prior_fail"
    return "stable" if accepted(group, newer["value"], expected) else "regression"


def add(rows, group, name, prior, current, reference, expected):
    assert accepted(group, reference, expected), (group, name)
    rows.append(dict(project=group, case=name, prior=prior, current=current,
                     reference=reference, expected=expected))


def load_archived(diagnostics, used):
    read = lambda pattern: source(diagnostics, "20261207-" + pattern, used)
    rows = []

    val = {r["version"]: r["json"] for r in read("025604-*/*原生回放*.json") if r["op"] == "run"}
    add(rows, "JobForge", "results-object", val["round2"], val["round3"],
        val["reference"], val["reference"])

    val = read("030622-*/*原始观测*.json")
    versions = ("round6_clean-6", "round7_incremental-7", "round7_clean-7")
    for name in ("if_else", "todo_nested_calls"):
        outputs = [next(line for line in val[v] if f'scenario="{name}"' in line) for v in versions]
        after = re.search(r'actual="expected: ([\d -]+) \| actual: ([\d -]+)"', outputs[1])
        assert all("status=success" in outputs[i] for i in (0, 2)) and after
        good, bad = [[int(x) for x in entry.split()] for entry in after.groups()]
        add(rows, "MiniCC", name, good, bad, good, good)

    val = read("032858-*/*独立算术核验*.json")
    add(rows, "mlreport", "binary-auc", *(val["auc"][key] for key in ("round1", "round2", "reference2")),
        val["expected_auc"])

    val = read("040050-*/分批写入结果.json")
    for rep in range(1, 7):
        obs = {r["version"]: [r["first"], r["second"], r["final"]] for r in val
               if r["repeat"] == rep and r["control"] == "line"}
        add(rows, "ripgrep", f"two-writes-{rep}", obs["14.1.1"], obs["15.0.0"], obs["15.1.0"],
            [["match first"], ["match second"], ["match first", "match second"]])

    for group, versions in (("Django", ("5.1.8", "5.2", "5.2.1")),
                            ("Pydantic", ("2.11.10", "2.12.0", "2.12.4"))):
        values = [read(f"023429-*/{group}-{v}.json")["rows"] for v in versions]
        for a, b, c in zip(*values, strict=True):
            assert a["input"] == b["input"] == c["input"]
            add(rows, group, json.dumps(a["input"], sort_keys=True), a["observed"], b["observed"],
                c["observed"], c["expected"])
    return rows


def load_ruff(rows):
    data = json.loads((ROOT / "Ruff两次格式化原始观察-12-07.json").read_text())
    grouped = defaultdict(dict)
    for record in data:
        if record["repeat"] == 1:
            grouped[record["case"]][record["version"]] = [record["first"], record["second"]]
    for name, values in sorted(grouped.items()):
        reference = values["0.9.2"]
        if not accepted("Ruff", reference, None):
            reference = values["0.8.6"]
        for a, b in (("0.8.6", "0.9.0"), ("0.9.0", "0.9.1"), ("0.9.1", "0.9.2")):
            add(rows, "Ruff", f"{name}:{a}->{b}", values[a], values[b], reference, reference)
    return grouped


def conditions(entry):
    def wrap(value):
        return dict(capture=True, value=value)

    yield "observed", [wrap(entry[k]) for k in ("prior", "current")]
    good = wrap(entry["reference"])
    yield "same_good", [good, good]
    for name, failure in (
        ("missing", wrap(None)),
        ("launch_failure", dict(capture=False, value=None)),
        ("unreadable", wrap("<undecodable capture>")),
    ):
        yield "prior_" + name, [failure, good]
        yield "current_" + name, [good, failure]


def score(entries):
    output = []
    for row in entries:
        project, expected = row["project"], row["expected"]
        for condition, pair in conditions(row):
            label = "capture_control" if condition not in CONDITIONS[:2] else "known_good"
            if condition == "observed":
                if not accepted(project, pair[0]["value"], expected):
                    label = "prior_failed"
                elif not accepted(project, pair[1]["value"], expected):
                    label = "observed_regression"
            output.append(dict(project=project, case=row["case"], condition=condition, label=label,
                               **{rule: rank(project, pair, expected, rule) for rule in RULES}))
    return output


def write_csv(file, rows):
    with file.open("w") as out:
        writer = csv.DictWriter(out, fieldnames=rows[0].keys(), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("diagnostics", type=Path)
    args = parser.parse_args()
    used = {}
    entries = load_archived(args.diagnostics, used)
    versions = load_ruff(entries)
    rows = score(entries)
    write_csv(ROOT / "逐例规则对照-12-07.csv", rows)
    bins = defaultdict(Counter)
    for row in rows:
        for rule in RULES:
            bins[("all", row["label"], rule)][row[rule]] += 1
            bins[(row["project"], row["label"], rule)][row[rule]] += 1
    totals = [dict(project=p, label=label, rule=rule, **{name: counts[name] for name in (
        "regression", "stable", "prior_fail", "unresolved_capture",
        "unresolved_shape", "unresolved_success_shape"
    )}) for (p, label, rule), counts in sorted(bins.items())]
    write_csv(ROOT / "消融汇总-12-07.csv", totals)
    (ROOT / "固定来源哈希-12-07.json").write_text(json.dumps(used, indent=2, ensure_ascii=False) + "\n")
    (ROOT / "观察与参考断言-12-07.json").write_text(json.dumps(entries, ensure_ascii=False, indent=2) + "\n")
    for name, group in versions.items():
        print(name, {v: accepted("Ruff", obs, None) for v, obs in group.items()})
    print("historical pairs", len(entries), "verdict rows", len(rows))
    for row in totals:
        if row["project"] == "all":
            print(row)


if __name__ == "__main__":
    main()
