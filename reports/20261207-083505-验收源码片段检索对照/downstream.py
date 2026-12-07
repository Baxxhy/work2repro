"""Use automatically retrieved windows in the existing observation-choice task."""
import argparse
from collections import Counter
import json
from pathlib import Path
from statistics import median
import subprocess
import sys

ROOT = Path(__file__).resolve().parent
PREVIOUS = "20261207-082407-固定输入观察选择与源码对照"
REVISION = "5b695c66ccb56729e5617573a1162bd3271b203b"
DRIVER = "20261207-081546-自动选择验收观测盲测"
DRIVER_REVISION = "3a2e0adc1eea66b2f3da52cbf3a4123dfacc92dd"
TASKS = {"pre_init": "attrs_pre_init", "transformer_alias": "attrs_transformer", "ripgrep": "ripgrep_timing"}
METHODS = ("bm25", "facets_links")


def retrieve(repository, revision, path):
    return subprocess.check_output(
        ["git", "-C", str(repository), "show", f"{revision}:reports/{path}"], text=True
    )


def dump(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n")


def prepare(repository, roots):
    original = json.loads(retrieve(repository, REVISION, PREVIOUS + "/冻结请求-12-07.json"))
    locations = json.loads((ROOT / "检索排序-12-07.json").read_text())["rankings"]
    queries = {row["id"]: row for row in json.loads((ROOT / "queries.json").read_text())}
    base = [row for row in original if row["info"] == "source" and row["mode"] == "predictions"]
    assert len(base) == 24
    by_task = {}
    for name, key in TASKS.items():
        corpus = Path(roots[queries[key]["tree"]])
        by_task[name] = {}
        for policy in METHODS:
            excerpts = []
            amount = 0
            for candidate in locations[key][policy][:5]:
                lines = (corpus / candidate["path"]).read_text().splitlines()
                excerpt = lines[candidate["start"] - 1:candidate["end"]]
                amount += len(excerpt)
                excerpts.append(f'{candidate["path"]}:{candidate["start"]}\n' + "\n".join(excerpt))
            assert amount <= 240
            by_task[name][policy] = "\n\n".join(excerpts)
    requests = []
    for item in base:
        prefix = item["prompt"].split("\nCandidate implementation excerpts, taken from the version to evaluate:", 1)[0]
        for policy in METHODS:
            requests.append({
                **item, "id": item["id"] + "-" + policy, "info": policy,
                "prompt": (prefix + "\nCandidate implementation excerpts, taken from the version to evaluate:\n"
                           + by_task[item["task"]][policy]),
            })
    dump(ROOT / "下游冻结请求-12-07.json", requests)


def driver(repository):
    body = retrieve(repository, DRIVER_REVISION, DRIVER + "/generate.py")
    namespace = {"__name__": "blind_driver", "__file__": str(ROOT / "downstream.py")}
    # Driver expects the same frozen prompt filename in its own experiment root.
    output = ROOT / "模型复核"
    output.mkdir(exist_ok=False)
    (output / "冻结请求-12-07.json").write_bytes((ROOT / "下游冻结请求-12-07.json").read_bytes())
    exec(compile(body, "archived_blind_generation.py", "exec"), namespace)
    namespace["ROOT"] = output
    sys.argv = [sys.argv[0], "--workers", "8"]
    namespace["main"]()


def score(repository):
    package = (repository / "reports" / PREVIOUS).resolve()
    sys.path.insert(0, str(package))
    import score as archived

    archived.ROOT = ROOT / "模型复核"
    raw = json.loads(retrieve(repository, REVISION, PREVIOUS + "/原生评分证据-12-07.json"))
    requests = json.loads((ROOT / "下游冻结请求-12-07.json").read_text())
    rows = [archived.measure(request, raw) for request in requests]
    groups = {}
    for task in ("all", *TASKS):
        streams = {}
        for policy in METHODS:
            filtered = [row for row in rows if row["info"] == policy and (task == "all" or row["task"] == task)]
            valid = [row for row in filtered if row["status"] == "valid"]
            tokens = [row["tokens"] for row in valid if row["tokens"] is not None]
            streams[policy] = {
                "attempts": len(filtered), "valid": len(valid), "possible": sum(row["possible"] for row in filtered),
                "all_targets": sum(row["all_targets"] for row in valid),
                "event_distinguishes": sum(row["event_distinguishes"] for row in valid),
                "implementation_correct": sum(row["implementation_correct"] for row in valid),
                "predicted_fields": 4 * len(valid), "median_output_tokens": median(tokens) if tokens else None,
            }
        groups[task] = streams
    paired = Counter()
    identified = {(row["plan"], row["info"]): row for row in rows}
    for plan in {row["plan"] for row in rows}:
        both = tuple(identified[plan, policy].get("all_targets", False) for policy in METHODS)
        paired[("both" if both == (True, True) else "bm25_only" if both[0]
                else "links_only" if both[1] else "neither")] += 1
    groups["paired"] = dict(paired)
    dump(ROOT / "已检索源码的观测选择-12-07.json", {"summary": groups, "rows": rows})
    print(json.dumps(groups, ensure_ascii=False, indent=2))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("repository", type=Path)
    act = parser.add_mutually_exclusive_group(required=True)
    act.add_argument("--prepare", type=Path)
    act.add_argument("--generate", action="store_true")
    act.add_argument("--score", action="store_true")
    args = parser.parse_args()
    if args.prepare:
        prepare(args.repository, json.loads(args.prepare.read_text()))
    elif args.generate:
        driver(args.repository)
    else:
        score(args.repository)


if __name__ == "__main__":
    main()
