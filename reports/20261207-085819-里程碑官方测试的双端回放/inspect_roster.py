"""Compute exact test-identity carryover on the public ripgrep dependency graph."""
import argparse
import csv
import hashlib
import json
from pathlib import Path

STAGES = ("milestone_seed_5f5da48_1_sub-01", "milestone_seed_5f5da48_1_sub-02")
CATEGORIES = ("fail_to_pass", "none_to_pass")


def load(root, milestone):
    path = root / "test_results" / milestone / f"{milestone}_classification.json"
    return json.loads(path.read_text())["stable_classification"] if path.is_file() else None


def advancement(classification):
    return set().union(*(classification[category] for category in CATEGORIES))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    edges = []
    for table in ("dependencies.csv", "additional_dependencies.csv"):
        with (args.root / table).open() as stream:
            for edge in csv.DictReader(stream):
                if edge["type"] != "FUNC" or edge["strength"] != "Strong":
                    continue
                source = load(args.root, edge["source_id"])
                target = load(args.root, edge["target_id"])
                summary = {"table": table, "source": edge["source_id"], "target": edge["target_id"]}
                if source is None or target is None:
                    edges.append({**summary, "classifications_available": False})
                    continue
                old_tests = advancement(source)
                retained = set(target["pass_to_pass"])
                edges.append({
                    **summary,
                    "classifications_available": True,
                    "source_advancement": sorted(old_tests),
                    "target_reference_preserves": sorted(old_tests & retained),
                    "not_in_target_reference_p2p": sorted(old_tests - retained),
                    "target_reference_p2p_count": len(retained),
                    "target_advancement": sorted(advancement(target)),
                })
    selected = [edge for edge in edges if (edge["source"], edge["target"]) == STAGES]
    assert len(selected) == 1 and selected[0]["classifications_available"]
    assert len(selected[0]["source_advancement"]) == len(selected[0]["target_reference_preserves"]) == 9
    assert len(selected[0]["target_advancement"]) == 10
    files = sorted(path for path in args.root.rglob("*") if path.is_file())
    document = {
        "edges": edges,
        "input_sha256": {
            str(path.relative_to(args.root)): hashlib.sha256(path.read_bytes()).hexdigest()
            for path in files
        },
    }
    args.output.write_text(json.dumps(document, ensure_ascii=False, indent=2) + "\n")
    for table in ("dependencies.csv", "additional_dependencies.csv"):
        rows = [edge for edge in edges if edge["table"] == table and edge["classifications_available"]]
        print(table, len(rows), sum(len(row["source_advancement"]) for row in rows),
              sum(len(row["target_reference_preserves"]) for row in rows))


if __name__ == "__main__":
    main()
