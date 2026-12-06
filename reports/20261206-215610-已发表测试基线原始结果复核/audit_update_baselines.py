"""Verify published update spreadsheets and characterize the current CommitUp task archive."""
import argparse
from collections import Counter
import csv
import hashlib
import json
from pathlib import Path
import re

import openpyxl


def load_sheet(path):
    with path.open("rb") as stream:
        book = openpyxl.load_workbook(stream, read_only=True, data_only=True)
        rows = list(book.active.values)
        book.close()
    return rows


def update_rows(directory):
    sets = []
    for path in sorted(directory.glob("result-*.xlsx")):
        model = path.stem.removeprefix("result-")
        header, *rows = load_sheet(path)
        assert header == ("project", "commit", "number", "java", "new state", "old state", "state", "times")
        samples = [dict(zip(header, row, strict=True)) for row in rows if row[0] is not None]
        keys = {(r["project"], r["commit"], r["number"]) for r in samples}
        assert len(keys) == len(samples)
        evaluation = load_sheet(directory / f"evaluation-{model}.xlsx")
        total = next(row for row in evaluation if row[0] == "total")
        state = Counter(r["state"] for r in samples)
        assert total[5] == len(samples)
        assert list(total[7:11]) == [state[i] for i in range(4)]
        sets.append((model, samples, total))
    return sets


def summarize(model, rows, total):
    statuses = Counter(r["state"] for r in rows)
    old = Counter(row["old state"] for row in rows)
    project = Counter(row["project"] for row in rows)
    assert all(r["new state"] == 3 for r in rows)
    return [model, len(project), total[4], len(rows), statuses[0], statuses[1], statuses[2], statuses[3],
            statuses[1] + statuses[2] + statuses[3], statuses[2] + statuses[3],
            old[3], sum(r["state"] == 3 and r["old state"] != 3 for r in rows),
            sum(r["state"] != 3 and r["old state"] == 3 for r in rows)]


def commitup(path, sets):
    data = json.loads(path.read_text())
    assert len({r["instance_id"] for r in data}) == len(data)
    assert all(re.fullmatch("[0-9a-f]{40}", r["commit"]) for r in data)
    projects = Counter(r["project"] for r in data)
    refs = {(r["project"], r["commit"]) for r in data}
    declared = {r["project"]: r["repo"] for r in data}
    overlap = {}
    for model, rows, _ in sets:
        old_refs = {(r["project"], r["commit"]) for r in rows}
        common = {ref for ref in refs if (declared[ref[0]], ref[1]) in old_refs}
        overlap[model] = {
            "shared_repo_and_commit": len(common),
            "per_project": dict(sorted(Counter(p for p, _ in common).items())),
        }
    with path.open("rb") as stream:
        digest = hashlib.file_digest(stream, "sha256").hexdigest()
    return {
        "sha256": digest,
        "rows": len(data),
        "project_count": len(projects),
        "unique_repo_commit": len(refs),
        "nonempty_summary_commit": sum(bool(r.get("summary_commit", "").strip()) for r in data),
        "has_explicit_parent": sum(bool(r.get("parent") or r.get("base_commit")) for r in data),
        "fields": dict(sorted(Counter(key for row in data for key in row).items())),
        "project_distribution": {p: {"rows": projects[p], "unique_commits": sum(1 for ref in refs if ref[0] == p)}
                                 for p in sorted(projects)},
        "reaccept_overlap_on_available_ids": overlap,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path)
    parser.add_argument("update_csv", type=Path)
    parser.add_argument("commitup_json", type=Path)
    args = parser.parse_args()
    all_runs = update_rows(args.input)
    assert len(all_runs) == 4
    with args.update_csv.open("w") as stream:
        writer = csv.writer(stream, lineterminator="\n")
        writer.writerow(["model", "projects", "original_samples", "configured_samples",
                         "compile_error", "test_failure", "undercovered", "full_coverage_pass",
                         "compiled", "execution_pass", "old_state_full_coverage_pass", "newly_full_coverage_pass", "old_full_pass_lost"])
        for run in all_runs:
            writer.writerow(summarize(*run))
    args.commitup_json.write_text(json.dumps(commitup(args.input / "commitup-data", all_runs), indent=2) + "\n")
