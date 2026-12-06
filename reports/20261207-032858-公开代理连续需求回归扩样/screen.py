"""Count matched ordinary behavior regressions from public benchmark verifier logs."""
from argparse import ArgumentParser
from collections import Counter, defaultdict
import csv
import json
from pathlib import Path
import re
import subprocess
import tarfile

ROOT = Path(__file__).resolve().parent
with (ROOT / "任务纳入范围-12-07.csv").open() as scope:
    TASKS = {row["task_id"]: row["name"] for row in csv.DictReader(scope) if row["selected"] == "True"}
SCOPED_OUT = re.compile(r"\b(?:security|secret|credential|sandbox|permission|authentication|authorization|"
                        r"escape|injection|exploit|traversal|shell metacharacter|redact|symlink|malicious|path safety|unsafe path|token leakage|privilege|sensitive|attack|password|tamper)\w*\b", re.I)
VERIFIER = re.compile(
    r"/(?P<task>theme_[^/]+)/harbor_jobs/(?P<model>[^/]+)/(?P<stamp>[^/]+)/(?P<trial>[^/]+)/"
    r"steps/round-(?P<round>\d+)/verifier/test-stdout\.txt$")
CASE = re.compile(r'^CASE_RESULT case_id=(\S+) origin_step=(\S+) requirement_ref=(\S+) case_type=(\S+) '
                  r'status=(\S+) intent="(.*?)" scenario="(.*?)" input=', re.M)
SUMMARY = re.compile(r"^CASE_SUMMARY total_cases=(\d+) success_count=(\d+) fail_count=(\d+)", re.M)


def parse(content, round_number, counters):
    results, duplicates = {}, set()
    count = Counter()
    for match in CASE.finditer(content):
        _, origin, ref, style, status, intent, scenario = match.groups()
        count["parsed"] += 1
        if SCOPED_OUT.search(f"{ref} {intent} {scenario}"):
            count["scope_excluded"] += 1
            continue
        where = re.fullmatch(r"round-(\d+)", origin)
        if not where and origin != "base":
            count["unresolved_origin"] += 1
            continue
        level = int(where[1]) if where else 0
        if status not in {"success", "fail"} or level > round_number:
            count["unresolved_label"] += 1
            continue
        key = (level, ref, scenario)
        if key in results:
            duplicates.add(key)
        results[key] = {"status": status, "kind": style, "intent": intent}
    for key in duplicates:
        results.pop(key)
    count["duplicate_keys"] = len(duplicates)
    manifest = SUMMARY.findall(content)
    if manifest:
        count["official_summaries"] = 1
        count["manifest_matches_lines"] = int(sum(int(x[0]) for x in manifest) == count["parsed"])
    counters.update(count)
    return results, count


def scan_archive(archive, counters):
    with subprocess.Popen(["zstd", "-dc", str(archive)], stdout=subprocess.PIPE) as unzipped:
        with tarfile.open(fileobj=unzipped.stdout, mode="r|") as stream:
            for item in stream:
                match = VERIFIER.search(item.name)
                if not match or not item.isfile() or match["task"] not in TASKS:
                    continue
                counters["selected_logs"] += 1
                content = stream.extractfile(item).read().decode("utf-8", errors="replace")
                round_number = int(match["round"])
                data, counts = parse(content, round_number, counters)
                yield {**match.groupdict(), "round": round_number, "path": item.name,
                       "cases": data, "counts": counts, "archive": archive.name}
        unzipped.stdout.read()
        assert unzipped.wait() == 0


def write(name, rows):
    fields = list(dict.fromkeys(k for r in rows for k in r))
    with (ROOT / name).open("w", newline="") as handle:
        csv_writer = csv.DictWriter(handle, fieldnames=fields, lineterminator="\n")
        csv_writer.writeheader()
        csv_writer.writerows(rows)


def main():
    cli = ArgumentParser(description=__doc__)
    cli.add_argument("archive", type=Path, nargs="+")
    args = cli.parse_args()
    by_trial, counts = defaultdict(dict), Counter()
    for archive in args.archive:
        for log in scan_archive(archive, counts):
            key = (log["task"], log["model"], log["stamp"], log["trial"])
            assert log["round"] not in by_trial[key]
            by_trial[key][log["round"]] = log

    stage_rows, pair_rows, strict_pairs, weaker, baselines = [], [], [], [], []
    for (task, model, stamp, trial), rounds in sorted(by_trial.items()):
        for stage, log in sorted(rounds.items()):
            base = {"task": TASKS[task], "model": model, "stamp": stamp, "trial": trial,
                    "round": stage, "archive": log["archive"], "verifier_path": log["path"]}
            cases = log["cases"]
            current = [r for k, r in cases.items() if k[0] == stage]
            old = {k: r for k, r in cases.items() if k[0] < stage}
            normal = [r for r in current if r["kind"] in {"core", "integration"}]
            meta = {**base, "retained_records": len(old), "current_records": len(current),
                    "current_passes": sum(r["status"] == "success" for r in current),
                    "new_business_records": len(normal),
                    "new_business_passes": sum(r["status"] == "success" for r in normal),
                    "parsed_cases": log["counts"]["parsed"],
                    "summary_matches": bool(log["counts"]["manifest_matches_lines"])}
            stage_rows.append(meta)
            if stage - 1 not in rounds:
                continue
            prev = rounds[stage - 1]["cases"]
            joined = old.keys() & prev.keys()
            shared = {key for key in joined if key[0] > 0}
            failed = sorted(k for k in shared if prev[k]["status"] == "success" and old[k]["status"] == "fail")
            previous_pass_refs = {k[:2] for k, case in prev.items() if case["status"] == "success"}
            broad_failures = sorted(k for k, case in old.items() if k[:2] in previous_pass_refs
                                    and case["status"] == "fail")
            both_summary_match = bool(log["counts"]["manifest_matches_lines"] and
                                      rounds[stage - 1]["counts"]["manifest_matches_lines"])
            base_failures = sorted(k for k in joined - shared
                                   if prev[k]["status"] == "success" and old[k]["status"] == "fail")
            latest_all_pass = bool(normal) and meta["current_passes"] == len(current)
            business_all_pass = bool(normal) and meta["new_business_passes"] == len(normal)
            delta = {**meta, "shared_old_cases": len(shared), "older_pass_then_fail": len(failed),
                     "older_refs_pass_then_fail": len(broad_failures), "all_new_pass": latest_all_pass, "both_summary_match": both_summary_match,
                     "shared_base_cases": len(joined - shared), "base_pass_then_fail": len(base_failures),
                     "all_new_business_pass": business_all_pass}
            pair_rows.append(delta)
            if latest_all_pass and failed:
                strict_pairs.append({**delta, "witness_keys": failed})
            if latest_all_pass and base_failures:
                baselines.append({**delta, "witness_keys": base_failures})
            if latest_all_pass and broad_failures:
                weaker.append({**delta, "candidate_keys": broad_failures})
    write("代理轨迹逐阶段分母-12-07.csv", stage_rows)
    write("相邻阶段的新旧回归-12-07.csv", pair_rows)
    (ROOT / "严格候选与规则追溯线索-12-07.json").write_text(json.dumps(
        {"strict": strict_pairs, "base_to_check": baselines, "requirement_level_to_check": weaker}, indent=2) + "\n")
    print(json.dumps({**counts, "trials": len(by_trial), "stage_pairs": len(pair_rows),
                      "strict_pairs": len(strict_pairs), "higher_level_candidates": len(weaker)}))


if __name__ == "__main__":
    main()
