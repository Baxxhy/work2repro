"""Count test-file overlap between consecutive changes in the frozen parquet."""
from collections import Counter, defaultdict
from pathlib import Path
import json
import sys

import pyarrow.parquet as pq


def summarize(path):
    columns = ["project_name", "rev1", "rev2", "test_file"]
    rows = pq.read_table(path, columns=columns).to_pylist()
    by_start = defaultdict(list)
    for row in rows:
        by_start[row["project_name"], row["rev1"]].append(row)

    overlapping = Counter()
    revision_chains = set()
    overlapping_revision_chains = set()
    sample_pair_count = 0
    for earlier in rows:
        project = earlier["project_name"]
        for later in by_start[project, earlier["rev2"]]:
            chain = (project, earlier["rev1"], earlier["rev2"], later["rev2"])
            revision_chains.add(chain)
            sample_pair_count += 1
            if earlier["test_file"] == later["test_file"]:
                overlapping[project] += 1
                overlapping_revision_chains.add(chain)
    return {
        "rows": len(rows),
        "sample_pairs": sample_pair_count,
        "revision_chains": len(revision_chains),
        "same_file_sample_pairs": sum(overlapping.values()),
        "same_file_revision_chains": len(overlapping_revision_chains),
        "same_file_project_distribution": dict(sorted(overlapping.items())),
    }


if __name__ == "__main__":
    base = Path(sys.argv[1])
    result = {split: summarize(base / f"{split}.parquet") for split in ("full", "lite")}
    print(json.dumps(result, indent=2))
