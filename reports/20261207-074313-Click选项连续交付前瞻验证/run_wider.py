"""Run the wider second-stage context on the same accepted parent artifacts."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path

from run import ROOT, TARGETS, baseline, job, observe


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("workspace", type=Path)
    parser.add_argument("--workers", type=int, default=4)
    args = parser.parse_args()
    work = args.workspace.resolve()
    base, reference = baseline()
    assert observe(work / "base") == {"observation": "observed", "results": base}
    # The previous accepted changes are visible and editable in this arm.
    TARGETS[2].update(TARGETS[1])
    parents = sorted((ROOT / "交付").glob("s1-m?-?/result.json"))
    assert len(parents) == 8
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        tasks = []
        for path in parents:
            parent = json.loads(path.read_text())
            if parent.get("verdict", {}).get("all_obligation_pass"):
                identifier = parent["id"]
                tasks.append(pool.submit(
                    job, 2, parent["model"], f"{identifier}-wide", work / identifier,
                    parent["runs"][0]["results"], work, reference,
                ))
        for task in tasks:
            task.result()


if __name__ == "__main__":
    main()
