"""Re-score existing native artifacts against scoped and broad reference predicates."""
import argparse
import csv
from functools import partial
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def read(root, files, source):
    match = list(root.glob(source))
    assert len(match) == 1, (source, match)
    file = match[0]
    raw = file.read_bytes()
    files[str(file.relative_to(root))] = hashlib.sha256(raw).hexdigest()
    return json.loads(raw)


def audit_scope(root):
    files = {}
    get = partial(read, root, files)
    d = get("20261207-043817-*/连续两轮原始观察-12-07.json")
    result = []
    for row in d["children"]:
        if "problem" in row or row["new_failed"]:
            continue
        result.append(dict(project="Click", unit="new_green_child", id=str(row["id"]),
                           candidate_status="Click8.1.8-derived",
                           scope_accept=not row["old_failed"],
                           broad_reference_accept=not row["old_differences_from_latest"],
                           difference_scope="second-round enum acceptance + prior string-display contract"))

    raw = get("20261207-003014-*/Nushell原生回放-12-07.json")["rows"]
    groups = {version: [item for item in raw if item["version"] == version and item["task"] == "format_bits"]
              for version in ("0.106.0", "0.107.0", "0.108.0")}
    for version, rows in groups.items():
        final = {(r["number"], r["mode"]): (r["exit"], r["stdout"], r["error_code"])
                 for r in groups["0.108.0"]}
        default = {r["number"]: r["independent_expected"] for r in groups["0.107.0"] if r["mode"] == "default"}
        observed = {(r["number"], r["mode"]): (r["exit"], r["stdout"], r["error_code"]) for r in rows}
        # At 0.107, support for explicit byte-order flags was outside the declared stage.
        # Only bare/default calls form the stage oracle. Full latest compares all modes.
        agrees = all(observed[(number, "default")] == (0, expected, None)
                     for number, expected in default.items())
        result.append(dict(project="Nushell", unit="version", id=version, candidate_status="released",
                           scope_accept=agrees, broad_reference_accept=observed == final,
                           difference_scope="0.107 default-byte-order obligation only"))
    for name in ("Black", "Prettier"):
        cases = get(f"20261207-021137-*/{name}原生回放-12-07.json")[name.lower()]
        for index, row in enumerate(cases):
            if name == "Black":
                if row["input"]["window"] == "after":
                    continue
                expected = dict(zip(("first_changed", "middle_changed", "last_changed"),
                                    row["expected_changes"], strict=True))
                latest_version = "24.3.0"
                scope = "approved line-window projection, including target and outside behavior"
            else:
                if row["input"]["window"] != "inside":
                    continue
                expected = {"outside_changed": False}
                latest_version = "1.16.0"
                scope = "outside declaration preservation only, no full candidate verdict"
            correct = row["outcomes"][latest_version]
            for version, candidate in row["outcomes"].items():
                observed = candidate["observed"]
                scoped = observed["accept"] and all(observed[k] == v for k, v in expected.items())
                exact = observed["accept"] and candidate["output"] == correct["output"]
                result.append(dict(project=name, unit="version_input", id=str(index),
                                   candidate_status=version, scope_accept=scoped,
                                   broad_reference_accept=exact, difference_scope=scope))
    return result, files


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("diagnostics", type=Path)
    rows, evidence = audit_scope(parser.parse_args().diagnostics)
    with (ROOT / "行为范围对照逐项-12-07.csv").open("w") as handle:
        writer = csv.DictWriter(handle, fieldnames=rows[0].keys(), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    summary = []
    for key in sorted({r["project"] for r in rows}):
        project = [r for r in rows if r["project"] == key]
        summary.append(dict(project=key, unit=project[0]["unit"], observations=len(project),
                            scope_only=sum(r["scope_accept"] and not r["broad_reference_accept"] for r in project),
                            broad_only=sum(not r["scope_accept"] and r["broad_reference_accept"] for r in project),
                            both=sum(r["scope_accept"] and r["broad_reference_accept"] for r in project),
                            neither=sum(not r["scope_accept"] and not r["broad_reference_accept"] for r in project)))
    (ROOT / "范围对照来源哈希-12-07.json").write_text(json.dumps(evidence, ensure_ascii=False, indent=2) + "\n")
    (ROOT / "范围对照汇总-12-07.json").write_text(json.dumps(summary, indent=2) + "\n")
    for row in summary:
        print(row)
