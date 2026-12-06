"""Audit pinned SWE-Milestone reference classifications without re-grading agents."""
import argparse
from collections import Counter, defaultdict
import csv
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
TYPES = ("pass_to_pass", "pass_to_fail", "pass_to_skipped", "pass_to_none",
         "fail_to_pass", "none_to_pass", "skipped_to_pass")
LOSSES = ("pass_to_fail", "pass_to_skipped", "pass_to_none")


def write(file, rows):
    with (ROOT / file).open("w", newline="") as out:
        writer = csv.DictWriter(out, fieldnames=rows[0].keys(), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def names(file):
    return set(file.read_text().split()) if file.exists() else set()


def read(root):
    rows = []
    flagged = []
    for project in sorted(root.iterdir()):
        if not project.is_dir():
            continue
        with (project / "milestones.csv").open(newline="") as handle:
            metadata = {row["id"]: row for row in csv.DictReader(handle)}
        ungraded = names(project / "non-graded_milestone_ids.txt")
        for source in sorted(project.glob("test_results/*/*classification.json")):
            raw = source.read_bytes()
            milestone = source.parent.name
            obj = json.loads(raw)
            stable = obj["stable_classification"]
            assert isinstance(stable, dict) and all(isinstance(stable[key], list) for key in TYPES)
            counts = {k: len(stable[k]) for k in TYPES}
            keys = [item for key in TYPES for item in stable[key]]
            assert len(set(keys)) == len(keys)
            row = dict(project=project.name, milestone=milestone,
                       present_in_catalog=milestone in metadata,
                       explicitly_non_graded=milestone in ungraded,
                       has_srs=(project / "srs" / milestone / "SRS.md").is_file(),
                       merged_from_attempts=obj.get("merged_from_attempts", 0),
                       sha256=hashlib.sha256(raw).hexdigest(),
                       **counts, blanket_prior_fails=any(counts[k] for k in LOSSES))
            rows.append(row)
            if row["pass_to_fail"]:
                flagged.append(dict(project=project.name, milestone=milestone,
                                    title=metadata.get(milestone, {}).get("title", ""),
                                    has_srs=row["has_srs"], triple=row["merged_from_attempts"] >= 3,
                                    test_ids=stable["pass_to_fail"]))
    return rows, flagged


def summarize(rows):
    groups = defaultdict(Counter)
    for row in rows:
        scopes = ["all"]
        if row["merged_from_attempts"] >= 3:
            scopes.append("three_or_more_attempts")
        if row["present_in_catalog"] and row["has_srs"] and not row["explicitly_non_graded"]:
            scopes.append("catalog_and_srs_not_marked_non_graded")
        for scope in scopes:
            for project in (row["project"], "all"):
                group = groups[(scope, project)]
                group["records"] += 1
                group.update({k: row[k] for k in TYPES})
                for k in LOSSES:
                    group[f"has_{k}"] += bool(row[k])
                group["has_prior_pass_nonpassing"] += row["blanket_prior_fails"]
    return [dict(scope=scope, project=project, **c) for (scope, project), c in sorted(groups.items())]


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("upstream", type=Path)
    rows, flagged = read(parser.parse_args().upstream)
    write("固定参考分类审计-12-07.csv", rows)
    stats = summarize(rows)
    write("参考判据分层汇总-12-07.csv", stats)
    (ROOT / "已通过转失败的参考记录-12-07.json").write_text(
        json.dumps(flagged, ensure_ascii=False, indent=2) + "\n"
    )
    for row in stats:
        if row["project"] == "all":
            print(row)
