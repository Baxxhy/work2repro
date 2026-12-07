"""Compare the fifth BM25 window with a window selected from a real stdin stack."""
import argparse
from collections import Counter
import json
from pathlib import Path
from statistics import median
import sys

import downstream
from retrieve import ROOT, WINDOW

SUB = ROOT / "运行栈下游"
METHODS = ("lexical", "stack")


def read(path):
    return json.loads(path.read_text())


def prepare(source_root):
    previous = read(ROOT / "下游冻结请求-12-07.json")
    stack = read(ROOT / "运行栈源码锚点-12-07.json")
    anchor = stack[0]["project_frames"][0]
    path = anchor["path"]
    start = max(1, anchor["line"] - WINDOW // 2)
    lines = (source_root / path).read_text().splitlines()
    snippet = f"{path}:{start}\n" + "\n".join(lines[start - 1:start - 1 + WINDOW])
    requests = []
    for record in previous:
        if (record["task"], record["info"]) != ("ripgrep", "bm25"):
            continue
        head, context = record["prompt"].split(
            "\nCandidate implementation excerpts, taken from the version to evaluate:\n", 1
        )
        # Split by the known path:line headings, not by blank lines in code.
        locations = read(ROOT / "检索排序-12-07.json")["rankings"]["ripgrep_timing"]["bm25"][:5]
        boundary = f'{locations[4]["path"]}:{locations[4]["start"]}\n'
        prefix, separator, _ = context.rpartition(boundary)
        assert separator
        changed = head + "\nCandidate implementation excerpts, taken from the version to evaluate:\n" + prefix + snippet
        for policy, prompt in (("lexical", record["prompt"]), ("stack", changed)):
            requests.append({
                **record, "id": record["id"] + "-" + policy, "info": policy, "prompt": prompt,
                "source_windows": locations if policy == "lexical" else [
                    *locations[:4], {"path": path, "start": start, "end": min(len(lines), start + WINDOW - 1)}
                ],
            })
    assert len(requests) == 16
    downstream.dump(SUB / "下游冻结请求-12-07.json", requests)


def run(repository):
    downstream.ROOT = SUB
    downstream.driver(repository)


def score(repository):
    package = (repository / "reports" / downstream.PREVIOUS).resolve()
    sys.path.insert(0, str(package))
    import score as archived

    archived.ROOT = SUB / "模型复核"
    truth = json.loads(downstream.retrieve(repository, downstream.REVISION,
                                           downstream.PREVIOUS + "/原生评分证据-12-07.json"))
    requests = read(SUB / "下游冻结请求-12-07.json")
    rows = [archived.measure(request, truth) for request in requests]
    summary = {}
    for policy in METHODS:
        selected = [row for row in rows if row["info"] == policy]
        valid = [row for row in selected if row["status"] == "valid"]
        tokens = [row["tokens"] for row in valid if row["tokens"] is not None]
        summary[policy] = {
            "attempts": len(selected), "valid": len(valid), "possible": sum(row["possible"] for row in selected),
            "all_targets": sum(row["all_targets"] for row in valid),
            "implementation_correct": sum(row["implementation_correct"] for row in valid),
            "predicted_fields": 4 * len(valid), "median_output_tokens": median(tokens) if tokens else None,
        }
    matched = {(row["plan"], row["info"]): row for row in rows}
    outcomes = Counter()
    for plan in sorted({row["plan"] for row in rows}):
        pair = tuple(matched[plan, policy].get("all_targets", False) for policy in METHODS)
        outcomes["both" if pair == (True, True) else "lexical_only" if pair[0]
                 else "stack_only" if pair[1] else "neither"] += 1
    summary["paired"] = dict(outcomes)
    downstream.dump(SUB / "运行栈下游对照结果-12-07.json", {"summary": summary, "rows": rows})
    print(json.dumps(summary, ensure_ascii=False, indent=2))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("repository", type=Path)
    act = parser.add_mutually_exclusive_group(required=True)
    act.add_argument("--prepare", type=Path)
    act.add_argument("--generate", action="store_true")
    act.add_argument("--score", action="store_true")
    args = parser.parse_args()
    if args.prepare:
        prepare(args.prepare)
    elif args.generate:
        run(args.repository)
    else:
        score(args.repository)


if __name__ == "__main__":
    main()
