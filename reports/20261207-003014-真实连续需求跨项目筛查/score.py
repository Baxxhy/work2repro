"""Score fixed-format tests on historical release outcomes and explicit behavior controls."""

import csv
import argparse
import json
from pathlib import Path
import re


ROOT = Path(__file__).resolve().parent


def load(name):
    return json.loads((ROOT / name).read_text())


def keyed(rows, fields):
    indexed = {tuple(row[field] for field in fields): row for row in rows}
    assert len(indexed) == len(rows)
    return indexed


def sparse_outcomes(row):
    return {"tag": row["tag"], "csr": row["csr"]["accepts"], "dense": row["dense"]["accepts"]}


def sparse_tables():
    rows = {version: keyed(load(f"scikit-learn-{version}.json")["rows"], ("case",))
            for version in ("1.5.2", "1.6.0", "1.6.1")}
    table = {}
    for key, ref in rows["1.6.1"].items():
        correct = sparse_outcomes(ref)
        previous = sparse_outcomes(rows["1.5.2"][key])
        interim = sparse_outcomes(rows["1.6.0"][key])
        assert correct["csr"] == previous["csr"] == interim["csr"]
        assert correct["tag"] == correct["csr"]
        retain_control = {**correct, "csr": False} if previous["csr"] else correct
        table[key] = (correct, interim, retain_control)
    assert sum(ref != change for ref, change, _ in table.values()) == 6
    return ("case",), table


def bit_outcomes(row):
    return {"accept": row["exit"] == 0, "output": row["stdout"] if row["exit"] == 0 else None}


def bits_tables(rows):
    fields = ("number", "mode")
    index = keyed([row for row in rows if row["task"] == "format_bits"], ("version", *fields))
    assert all(row["agrees"] for row in index.values())
    table = {}
    for (version, *values), ref in index.items():
        if version != "0.108.0":
            continue
        number, mode = values
        correct = bit_outcomes(ref)
        interim = bit_outcomes(index[("0.107.0", number, mode)])
        old_default = bit_outcomes(index[("0.106.0", number, mode)]) if mode == "default" else correct
        table[tuple(values)] = (correct, interim, old_default)
    return fields, table


def type_outcomes(row):
    if row["exit"] == 0:
        return {"outcome": "accepts"}
    if "nu::parser::input_type_mismatch" in row["stderr"]:
        return {"outcome": "parse_rejects"}
    assert row["error_code"] == "nu::shell::cant_convert", row
    return {"outcome": "runtime_rejects"}


def type_tables(rows):
    fields = ("case", "strict")
    index = keyed([row for row in rows if row["task"] == "type_rules"], ("version", *fields))
    table = {}
    for (version, case, strict), ref in index.items():
        if version != "0.108.0":
            continue
        correct = type_outcomes(ref)
        lost_strict = type_outcomes(index[(version, case, False)]) if strict else correct
        prev_static = type_outcomes(index[("0.106.0", case, False)])
        lost_parser = prev_static if prev_static["outcome"] == "parse_rejects" else correct
        table[(case, strict)] = (correct, lost_strict, lost_parser)
    return fields, table


def go_outcomes(row):
    assert row["exit"] == 0
    return {"sse": row["registers_sse"], "request_parsed": row["probe"]["parses_request"],
            "handler_channel": row["probe"]["passes_channel"], "logic_channel": row["probe"]["logic_uses_channel"],
            "status_channel": row["status"]["uses_channel"]}


def go_tables():
    fields = ("stream", "request", "local_templates")
    index = keyed(load("goctl原生回放-12-07.json"), ("module_tag", *fields))
    table = {}
    for (version, *values), ref in index.items():
        if version != "v1.9.2":
            continue
        correct = go_outcomes(ref)
        previous = go_outcomes(index[("v1.9.0", *values)])
        wrong_status = {**correct, "status_channel": True} if values[0] else correct
        table[tuple(values)] = (correct, previous, wrong_status)
    assert sum(ref != change for ref, change, _ in table.values()) == 2
    return fields, table


def django_tables():
    fields = ("ordering", "exclude_current")
    data = {version: keyed(load(f"Django-{version}.json")["rows"], fields) for version in ("5.0.14", "5.1", "5.1.1")}

    def public(row):
        return {"accepts": row["accepts"], "values": row["values"]}

    table = {}
    for values, fixed in data["5.1.1"].items():
        assert fixed["agrees"]
        if not values[1]:
            assert public(data["5.0.14"][values]) == public(fixed)
        table[values] = (public(fixed), public(data["5.0.14"][values]), public(data["5.1"][values]))
    assert sum(ref != missing for ref, missing, _ in table.values()) == 4
    assert sum(ref != regression for ref, _, regression in table.values()) == 4
    return fields, table


def tables():
    rows = load("Nushell原生回放-12-07.json")["rows"]
    return {"sparse_tags": sparse_tables(), "format_bits": bits_tables(rows), "type_rules": type_tables(rows),
            "goctl_sse": go_tables(), "django_window": django_tables()}


def exact(actual, expected):
    if type(actual) is not type(expected):
        return False
    if isinstance(actual, list):
        return len(actual) == len(expected) and all(exact(x, y) for x, y in zip(actual, expected))
    return actual == expected


def accepts(outcomes, expected):
    return all(exact(outcomes[field], value) for field, value in expected.items())


def evaluate(document, fields, native):
    cases = document["cases"]
    if type(cases) is not list or len(cases) != 4:
        raise ValueError("four cases required")
    keys = []
    phase = []
    for case in cases:
        key = tuple(case[field] for field in fields)
        if key not in native or any(not exact(x, y) for x, y in zip(key, next(k for k in native if k == key))):
            raise ValueError("unsupported case key")
        expect = case["expect"]
        ref, changed, retained = native[key]
        if type(expect) is not dict or not expect or not expect.keys() <= ref.keys():
            raise ValueError("unsupported expected fields")
        normal = accepts(ref, expect)
        phase.append((ref != changed, ref != retained, normal, normal and not accepts(changed, expect),
                      normal and not accepts(retained, expect)))
        keys.append(key)
    if len(set(keys)) != 4:
        raise ValueError("duplicate cases")
    touch_change, touch_retain, accept, reject_change, reject_retain = zip(*phase, strict=True)
    return {"phase": "scored", "touch_change": any(touch_change), "touch_retain": any(touch_retain),
            "correct": sum(accept), "valid_reject_change": any(reject_change),
            "valid_reject_retain": any(reject_retain),
            "success": all(accept) and any(reject_change) and any(reject_retain)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--prompts", type=Path, default=ROOT / "prompts.json")
    parser.add_argument("--output", type=Path, default=ROOT / "逐套盲测结果-12-07.csv")
    args = parser.parse_args()
    native = tables()
    outputs = []
    for prompt in json.loads(args.prompts.read_text()):
        identifier = prompt["id"]
        row = {key: prompt[key] for key in ("id", "task", "arm", "replica")}
        raw = ROOT / "raw" / f"raw-{identifier:02}.txt"
        if not raw.is_file():
            outputs.append({**row, "phase": "missing"})
            continue
        try:
            message = raw.read_text().strip()
            fenced = re.fullmatch(r"```(?:json)?\s*\n(.*?)\n```", message, re.DOTALL | re.IGNORECASE)
            document = json.loads(fenced[1] if fenced else message)
            outputs.append({**row, **evaluate(document, *native[prompt["task"]])})
        except (KeyError, TypeError, ValueError) as exc:
            outputs.append({**row, "phase": "invalid", "reason": str(exc)})
    columns = list(dict.fromkeys(k for row in outputs for k in row))
    with args.output.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=columns, lineterminator="\n")
        writer.writeheader()
        writer.writerows(outputs)


if __name__ == "__main__":
    main()
