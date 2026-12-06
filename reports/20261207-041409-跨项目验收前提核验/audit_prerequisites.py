"""Join exact verifier checks and diagnostic messages in three ordinary project archives."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import re

from index_witnesses import ROOT, write_csv

PROJECTS = {
    "theme_d11_w2_scientific_numerical_brownfield_modification__not_1234": (
        "CG+IC(0) converges on 25x25 Laplacian",
        "CG+IC(0)+RCM converges on 25x25 Laplacian",
        "RCM solution matches non-RCM solution on Laplacian",
    ),
    "theme_d5_w9_data_engineering_reproducibility_verification": (
        "audit sizes: input_size matches file", "audit sizes: output_size matches file",
    ),
    "theme_d1_w5_code_build_integration_e2e_wiring": (
        "cache keys differ when env changes",
    ),
}
LOG = re.compile(r'^CASE_RESULT .*?status=(\w+).*?scenario="([^"]+)" .*?actual="([^"]*)"')
MISSING = re.compile(r'^/tests/test\.sh: line \d+: /tmp/test_audit_sizes/out\.csv: No such file or directory$', re.M)


def check_file(path, root):
    rel = path.relative_to(root)
    prefix, _, model, stamp, trial, _, round_dir, _, _ = rel.parts[-9:]
    expected = PROJECTS[prefix]
    text = path.read_text()
    checks = {}
    for line in text.splitlines():
        match = LOG.match(line)
        if match and match[2] in expected:
            assert match[2] not in checks, (rel, match[2])
            checks[match[2]] = dict(status=match[1], recorded=match[3])
    if not all(s in checks and checks[s]["status"] in ("success", "fail") for s in expected):
        return None
    return dict(task=prefix, model=model, stamp=stamp, trial=trial, round=int(round_dir.split("-")[1]),
                archive_path=str(rel), sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
                missing_output=bool(MISSING.search(text)), checks=checks)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("extraction", type=Path)
    args = parser.parse_args()
    files = sorted(path for path in args.extraction.rglob("test-stdout.txt")
                   if path.parts[-9] in PROJECTS)
    rows = [row for path in files if (row := check_file(path, args.extraction)) is not None]
    (ROOT / "前提检查原始摘录-12-07.json").write_text(json.dumps(rows, indent=2) + "\n")
    counts = []
    for task in PROJECTS:
        family = [r for r in rows if r["task"] == task]
        all_logs = sum(p.parts[-9] == task for p in files)
        patterns = Counter(
            tuple(v["status"] for v in row["checks"].values()) + (row["missing_output"],)
            for row in family
        )
        for pattern, count in sorted(patterns.items()):
            counts.append(dict(task=task, all_logs=all_logs, matched_logs=len(family),
                               checks_in_log_order=list(family[0]["checks"]), statuses=pattern[:-1],
                               missing_output=pattern[-1], logs=count))
    write_csv(ROOT / "跨项目前提分布-12-07.csv", counts)

    for task in PROJECTS:
        family = [r for r in rows if r["task"] == task and r["missing_output"]]
        if family:
            print(task, "missing", len(family), "models", len({r["model"] for r in family}),
                  "output-check pass", sum(
                      r["checks"]["audit sizes: output_size matches file"]["status"] == "success"
                      for r in family
                  ))
    transitions = []
    index = {(r["trial"], r["round"]): r for r in rows}
    for key, current in index.items():
        trial, step = key
        previous = index.get((trial, step - 1))
        scenario = PROJECTS[current["task"]][-1]
        if previous and previous["checks"][scenario]["status"] == "success" and (
            current["checks"][scenario]["status"] == "fail"
        ):
            transitions.append(dict(task=current["task"], trial=trial, round=step,
                                    previous_missing_output=previous["missing_output"],
                                    previous=previous["checks"], current=current["checks"]))
    (ROOT / "前提检查通过转失败-12-07.json").write_text(
        json.dumps(transitions, indent=2) + "\n"
    )
    print("logs", len(files), "with full matched checks", len(rows))


if __name__ == "__main__":
    main()
