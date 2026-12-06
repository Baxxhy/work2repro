"""Summarize revision and file metadata from the official TestEvo-Bench update split."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path

import pyarrow.parquet as pq


def audit(path):
    fields = ["task_id", "project_name", "rev1", "rev2", "test_file"]
    rows = pq.read_table(path, columns=fields).to_pylist()
    pairs = {
        (row["project_name"], row["rev1"], row["rev2"]) for row in rows
    }
    old_versions = {(project, old) for project, old, _ in pairs}
    chains = [
        (project, old, new)
        for project, old, new in pairs
        if (project, new) in old_versions
    ]
    with path.open("rb") as stream:
        digest = hashlib.file_digest(stream, "sha256").hexdigest()
    result = {
        "sha256": digest,
        "fields": pq.read_schema(path).names,
        "rows": len(rows),
        "unique_task_ids": len({row["task_id"] for row in rows}),
        "project_distribution": dict(sorted(Counter(row["project_name"] for row in rows).items())),
        "distinct_project_revision_pairs": len(pairs),
        "pairs_whose_new_revision_is_another_pairs_old_revision": len(chains),
    }
    return result, {row["task_id"] for row in rows}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source_dir", type=Path)
    args = parser.parse_args()
    full, full_ids = audit(args.source_dir / "full.parquet")
    lite, lite_ids = audit(args.source_dir / "lite.parquet")
    print(json.dumps({"full": full, "lite": lite, "lite_ids_in_full": len(lite_ids & full_ids)}, indent=2))
