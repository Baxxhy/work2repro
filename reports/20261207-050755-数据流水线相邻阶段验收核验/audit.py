"""Join previously screened ordinary fixture checks to their archived raw receipts."""
import argparse
from collections import defaultdict
import csv
import hashlib
import json
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parent
CASE = re.compile(
    r'^CASE_RESULT case_id=(\S+) origin_step=round-(\d+) requirement_ref=(\S+) '
    r'case_type=\S+ status=(\S+) intent=".*?" scenario="(.*?)" input=.*? '
    r'expected="(.*?)" actual="(.*?)" failure_reason="(.*?)"$'
)
NUMBERS = re.compile(r'expected=(-?[0-9]+(?:\.[0-9]+)?) actual=(-?[0-9]+(?:\.[0-9]+)?)$')


def parse(path):
    cases = defaultdict(list)
    for line in path.read_text().splitlines():
        m = CASE.fullmatch(line)
        if m:
            case, origin, req, status, scenario, expected, actual, reason = m.groups()
            key = (int(origin), req, scenario)
            cases[key].append(dict(case=case, status=status, expected=expected, actual=actual, reason=reason))
    return cases


def evidence(source, pairs):
    sample = [r for r in pairs if r["trial"].endswith("UVyyhEy")]
    assert len(sample) == 1 and sample[0]["round"] == 3
    sample = sample[0]
    folder = source / sample["verifier_path"]
    project = next(source.glob("*/theme_d5_w9_data_engineering_reproducibility_verification"))
    blocks = []
    for stage in (2, 3):
        content = (project / f"steps/round-{stage}/tests/test.sh").read_text()
        blocks.append(content.split('echo "=== 2. Basic ingest ==="\n', 1)[1].split('echo "=== 3.', 1)[0])
    assert blocks[0] == blocks[1]
    (ROOT / "同一基础导入夹具-12-07.txt").write_text(blocks[0])
    trace = folder.parent.parent / "agent/trajectory.json"
    trial = json.loads(trace.read_text())
    step = next(s for s in trial["steps"] if s["step_id"] == 49)
    emitted = next(c["arguments"]["keystrokes"] for c in step["tool_calls"]
                   if c["arguments"].get("keystrokes", "").startswith("cat > /tmp/restore_cli.py"))
    function = re.search(r"(?ms)^func runIngest\(.*?^\}\n", emitted)[0]
    assert "os.WriteFile(output, b, 0644)" in function and "readFile(input)" in function
    (ROOT / "第3轮导入函数摘录-12-07.txt").write_text(function)
    return {"fixture_sha256": hashlib.sha256(blocks[0].encode()).hexdigest(),
            "trajectory_sha256": hashlib.sha256(trace.read_bytes()).hexdigest()}


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("extracted", type=Path)
    cli.add_argument("screened", type=Path)
    args = cli.parse_args()
    pairs = [r for r in json.loads(args.screened.read_text())["strict"]
             if r["task"] == "deterministic-data-pipeline-go"]
    receipts, overview = [], []
    for pair in pairs:
        r = pair["round"]
        prev = pair["verifier_path"].replace(f"/round-{r}/", f"/round-{r-1}/")
        paths = [args.extracted / p for p in (prev, pair["verifier_path"])]
        before, after = [parse(p) for p in paths]
        rows = []
        for key in map(tuple, pair["witness_keys"]):
            assert len(before[key]) == len(after[key]) == 1, (key, before[key], after[key])
            a, b = before[key][0], after[key][0]
            assert (a["status"], b["status"]) == ("success", "fail")
            numbers = NUMBERS.fullmatch(b["actual"])
            rows.append(dict(model=pair["model"], trial=pair["trial"], round=r, origin=key[0],
                             requirement=key[1], scenario=key[2], before=a, after=b,
                             numeric_mismatch=bool(numbers and numbers[1] != numbers[2])))
        receipts.extend(rows)
        overview.append(dict(model=pair["model"], trial=pair["trial"], after_round=r,
                             new_pass=pair["current_passes"], new_total=pair["current_records"],
                             paired_old=pair["shared_old_cases"], flips=len(rows),
                             numeric_mismatch=sum(x["numeric_mismatch"] for x in rows),
                             prior_log_sha256=hashlib.sha256(paths[0].read_bytes()).hexdigest(),
                             later_log_sha256=hashlib.sha256(paths[1].read_bytes()).hexdigest()))
    with (ROOT / "九组相邻阶段-12-07.csv").open("w", newline="") as f:
        writer = csv.DictWriter(f, overview[0], lineterminator="\n")
        writer.writeheader()
        writer.writerows(overview)
    report = dict(receipts=receipts, selected_case=evidence(args.extracted, pairs))
    (ROOT / "相邻断言原始回执-12-07.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n")
    print(len(overview), len(receipts), sum(r["numeric_mismatch"] for r in receipts))


if __name__ == "__main__":
    main()
