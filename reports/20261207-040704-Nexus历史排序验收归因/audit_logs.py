"""Audit archived Nexus history checks and classify pass-to-fail candidates."""
import argparse
import collections
import csv
import hashlib
import json
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parent
CHECK = re.compile(r'^CASE_RESULT .*?status=(\w+).*?scenario="T(3[6-9]) .*?" '
                   r'input="[^"]*" expected="[^"]*" actual="([^"]*)"')
REGRESSIONS = ROOT / "Nexus分轮判据记录-12-07.csv"


def digest(source):
    return hashlib.sha256(source.read_bytes()).hexdigest()


def load_log(base, source):
    rel = source.relative_to(base)
    model, stamp, trail, _, rnd, _, _ = rel.parts[-7:]
    checks = {}
    for line in source.read_text().splitlines():
        match = CHECK.match(line)
        if match:
            status, number, actual = match.groups()
            if number in checks:
                raise ValueError(f"duplicate check {number} in {rel}")
            checks[number] = status, actual
    out = dict(model=model, stamp=stamp, trial=trail, round=int(rnd.split("-")[1]),
               archive_path=str(rel), sha256=digest(source))
    for i in range(36, 40):
        out[f"T{i}_status"], out[f"T{i}_actual"] = checks.get(str(i), ("", ""))
    return out


def has_failed_command(row):
    return row["T36_status"] == "fail" and re.search(r"(?:^| )ec=[1-9]\d*", row["T36_actual"])


def write_csv(path, rows):
    with path.open("w") as output:
        writer = csv.DictWriter(output, fieldnames=rows[0].keys(), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive_extract", type=Path)
    args = parser.parse_args()
    rows = [load_log(args.archive_extract, p) for p in sorted(
        args.archive_extract.rglob("harbor_jobs/*/*/*/steps/round-*/verifier/test-stdout.txt")
    )]
    write_csv(REGRESSIONS, rows)
    counts = collections.Counter()
    transitions = []
    per_trail = collections.defaultdict(dict)
    for row in rows:
        counts["logs"] += 1
        per_trail[(row["model"], row["stamp"], row["trial"])][row["round"]] = row
        if row["T36_status"] and row["T39_status"]:
            counts["paired_checks"] += 1
            if has_failed_command(row):
                counts["command_failed"] += 1
                counts["command_failed_but_T39_passed"] += row["T39_status"] == "success"
            counts["T39_passed"] += row["T39_status"] == "success"
    for (model, stamp, trail), stages in per_trail.items():
        for latest, current in stages.items():
            previous = stages.get(latest - 1)
            if previous and previous["T39_status"] == "success" and current["T39_status"] == "fail":
                transitions.append(dict(model=model, stamp=stamp, trial=trail, round=latest,
                                        previous_T36=previous["T36_actual"],
                                        previous_command_failed=bool(has_failed_command(previous)),
                                        current_T36=current["T36_actual"],
                                        current_T39=current["T39_actual"]))
    write_csv(ROOT / "T39通过转失败-12-07.csv", transitions)
    counts["trials"] = len(per_trail)
    counts["models"] = len({key[0] for key in per_trail})
    counts["T39_pass_to_fail"] = len(transitions)
    counts["T39_pass_to_fail_after_bad_prerequisite"] = sum(
        t["previous_command_failed"] for t in transitions
    )
    print(json.dumps(counts, indent=2))


if __name__ == "__main__":
    main()
