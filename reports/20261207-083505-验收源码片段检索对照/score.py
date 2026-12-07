"""Score true line visibility without supplying those labels to the retriever."""
import csv
import hashlib
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parent


def main():
    roots = json.loads(Path(sys.argv[1]).read_text())
    queries = {query["id"]: query for query in json.loads((ROOT / "queries.json").read_text())}
    ranking = json.loads((ROOT / "检索排序-12-07.json").read_text())["rankings"]
    labels = json.loads((ROOT / "targets.json").read_text())
    assert set(queries) == set(ranking) == set(labels)
    resolved, report = {}, []
    for task, markers in labels.items():
        source = Path(roots[queries[task]["tree"]])
        for marker in markers:
            raw = (source / marker["path"]).read_bytes()
            lines = [index for index, line in enumerate(raw.decode().splitlines(), 1)
                     if marker["line_contains"] in line]
            if len(lines) != 1:
                raise ValueError(f'{task} {marker["path"]}: {marker["line_contains"]}: {lines}')
            row = {**marker, "line": lines[0], "file_sha256": hashlib.sha256(raw).hexdigest()}
            resolved.setdefault(task, []).append(row)
        for policy, output in ranking[task].items():
            ranks = [
                next((rank for rank, window in enumerate(output, 1)
                      if target["path"] == window["path"] and window["start"] <= target["line"] <= window["end"]), None)
                for target in resolved[task]
            ]
            files = {target["path"] for target in resolved[task]}
            file_hits = sum(file in {window["path"] for window in output[:5]} for file in files)
            report.append({
                "task": task, "policy": policy, "labels": len(ranks),
                "file_hit_at_5": file_hits > 0,
                "line_hit_at_1": any(rank == 1 for rank in ranks),
                "line_hit_at_5": any(rank is not None and rank <= 5 for rank in ranks),
                "all_lines_at_5": all(rank is not None and rank <= 5 for rank in ranks),
                "line_count_at_5": sum(rank is not None and rank <= 5 for rank in ranks),
                "line_hit_at_10": any(rank is not None and rank <= 10 for rank in ranks),
                "target_ranks": json.dumps(ranks),
            })
    results = {}
    for method in ("bm25", "facets", "facets_links"):
        selected = [row for row in report if row["policy"] == method]
        results[method] = {key: sum(row[key] for row in selected) for key in (
            "file_hit_at_5", "line_hit_at_1", "line_hit_at_5", "all_lines_at_5", "line_count_at_5", "line_hit_at_10"
        )}
        results[method]["tasks"] = len(selected)
    for filename, payload in (("源码行标签-12-07.json", resolved), ("检索得分-12-07.json", results)):
        (ROOT / filename).write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n")
    with (ROOT / "逐任务检索对照-12-07.csv").open("w", newline="") as destination:
        writer = csv.DictWriter(destination, list(report[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(report)
    print(json.dumps(results, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
