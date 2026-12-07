"""Run and recount the matched source localization supplement."""
import argparse
from collections import Counter
import json
from pathlib import Path
from statistics import median
import sys

from prepare import BLIND, BLIND_SHA, ROOT, git
import score

SUPPLEMENT = ROOT / "补测"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("repository", type=Path)
    parser.add_argument("--generate", action="store_true")
    args = parser.parse_args()
    if args.generate:
        source = git(args.repository, BLIND_SHA, BLIND, "generate.py")
        namespace = {"__name__": "archived_blind_driver", "__file__": str(Path(__file__).resolve())}
        exec(compile(source, "archived_blind_driver.py", "exec"), namespace)
        namespace["ROOT"] = SUPPLEMENT
        sys.argv = [sys.argv[0], "--workers", "6"]
        namespace["main"]()
    requests = json.loads((SUPPLEMENT / "冻结请求-12-07.json").read_text())
    observations = score.load("原生评分证据-12-07.json")
    score.ROOT = SUPPLEMENT
    rows = [score.measure(request, observations) for request in requests]
    stats = {}
    for info in ("extra_writer", "input_buffer"):
        selected = [row for row in rows if row["info"] == info]
        valid = [row for row in selected if row["status"] == "valid"]
        tokens = [row["tokens"] for row in selected if row["tokens"] is not None]
        stats[info] = {
            "attempts": len(selected), "valid": len(valid), "possible": sum(row["possible"] for row in selected),
            "all_targets": sum(row["all_targets"] for row in valid),
            "event_distinguishes": sum(row["event_distinguishes"] for row in valid),
            "implementation_correct": sum(row["implementation_correct"] for row in valid),
            "no_predicted_difference": sum(row["no_predicted_difference"] for row in valid),
            "median_output_tokens": median(tokens) if tokens else None,
        }
    mapping = {(row["plan"], row["info"]): row for row in rows}
    paired = Counter()
    for plan in {row["plan"] for row in rows}:
        pair = tuple(mapping[plan, info].get("all_targets", False) for info in ("extra_writer", "input_buffer"))
        paired["both" if pair == (True, True) else "writer_only" if pair[0]
               else "input_only" if pair[1] else "neither"] += 1
    stats["paired"] = dict(paired)
    text = json.dumps({"summary": stats, "rows": rows}, ensure_ascii=False, indent=2) + "\n"
    (SUPPLEMENT / "路径对照结果-12-07.json").write_text(text)
    print(json.dumps(stats, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
