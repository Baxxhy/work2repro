"""Audit fixed R9–10 logs and reproduce the old missing-file predicate."""
import argparse
import csv
import hashlib
import json
from pathlib import Path
import re
import subprocess
import tempfile


ROWS = "manifest detail: rows count is 3"
MASK = ("mask full: row 1 = ****", "mask full: row 2 = ****",
        "mask full: row 3 empty = empty", "mask full: header has masked")
NEW = ("manifest format: has checksum field", "manifest format: algorithm is blake2b-256",
       "manifest format: no blake2b field")
MISSING = "cannot open '/tmp/test_mask_full/out.csv'"


def cases(path):
    text = path.read_text()
    pairs = re.findall(r'(?m)^CASE_RESULT .*? status=(\w+) .*? scenario="([^"]+)"', text)
    result = {}
    for label in (ROWS, *MASK, *NEW):
        hits = [flag for flag, name in pairs if name == label]
        if hits:
            assert len(set(hits)) == 1, (label, hits)
            result[label] = hits[0]
    summary = re.search(r"(?m)^CASE_SUMMARY_BY_ORIGIN origin_step=round-10 total_cases=(\d+) success_count=(\d+)", text)
    return result, MISSING in text, tuple(map(int, summary.groups())) if summary else None


def survey(root):
    pairs = []
    for latest in sorted(root.glob("**/round-10/verifier/test-stdout.txt")):
        prior = latest.parents[2] / "round-9/verifier/test-stdout.txt"
        before, pre_missing, _ = cases(prior)
        after, post_missing, (new_total, new_pass) = cases(latest)
        assert len({*before} & {ROWS, *MASK}) == 5
        assert len({*after} & {ROWS, *MASK, *NEW}) == 8
        trial = latest.parents[3]
        pairs.append({"model": trial.parents[1].name, "trial": trial.name,
                      "rows_before": before[ROWS], "rows_after": after[ROWS],
                      "mask_before": " ".join(before[k] for k in MASK),
                      "mask_after": " ".join(after[k] for k in MASK),
                      "mask_missing_report_before": pre_missing, "mask_missing_report_after": post_missing,
                      "empty_cell_before": before[MASK[2]], "empty_cell_after": after[MASK[2]],
                      "manifest_migration": " ".join(after[k] for k in NEW),
                      "new_round_pass": new_pass, "new_round_total": new_total,
                      "round9_path": str(prior.relative_to(root)), "round10_path": str(latest.relative_to(root)),
                      "round9_sha256": hashlib.sha256(prior.read_bytes()).hexdigest(),
                      "round10_sha256": hashlib.sha256(latest.read_bytes()).hexdigest()})
    assert len(pairs) == len({row["trial"] for row in pairs}) == 13
    return pairs


def oracle_control():
    valid = "id,email,masked\n1,alice@example.com,****\n2,bob@test.org,****\n3,,\n"
    scenarios = {"correct_empty": valid, "nonempty": valid.replace("3,,", "3,,****"),
                 "absent": None, "truncated": valid.replace("3,,\n", ""),
                 "missing_field": valid.replace("email,masked", "email").replace("3,,", "3,")}
    result = []
    for name, text in scenarios.items():
        for repeat in (1, 2, 3):
            with tempfile.TemporaryDirectory() as tmp:
                path = Path(tmp) / "out.csv"
                if text is not None:
                    path.write_text(text)
                proc = subprocess.run(["/bin/bash", "-c", 'tail -1 "$1" | cut -d, -f3', "sh", str(path)],
                                      capture_output=True, text=True, check=True)
                old = proc.stdout.rstrip("\n") == ""
                records = list(csv.reader(path.read_text().splitlines())) if path.is_file() else []
                guarded = (len(records) == 4 and records[0] == ["id", "email", "masked"]
                           and all(len(row) == 3 for row in records[1:])
                           and records[-1][0] == "3" and records[-1][2] == "")
                assert guarded == (name == "correct_empty")
                assert old == (name in {"correct_empty", "absent", "missing_field"})
                result.append({"scenario": name, "repeat": repeat, "pipeline_exit": proc.returncode,
                               "tail_error": bool(proc.stderr), "old": old, "guarded": guarded})
    return result


def write_table(dest, rows):
    with dest.open("w") as f:
        out = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n")
        out.writeheader()
        out.writerows(rows)


def main(args):
    rows = survey(args.logs)
    write_table(args.output / "十三试验前后轮清单与脱敏-12-07.csv", rows)
    controls = oracle_control()
    write_table(args.output / "脱敏空值判据对照-12-07.csv", controls)
    row_loss = [r for r in rows if r["rows_before"] == "success" and r["rows_after"] == "fail"]
    full_mask = " ".join(("success",) * 4)
    output_loss = [r for r in rows if r["mask_before"] == full_mask and r["mask_missing_report_after"]]
    assert len(row_loss) == 1 and row_loss[0]["trial"].endswith("p25c9xm")
    assert len(output_loss) == 2 and all(not r["mask_before"].startswith("fail") for r in output_loss)
    assert all(r["empty_cell_after"] == "success" and r["new_round_pass"] == r["new_round_total"]
               for r in output_loss)
    assert len([r for r in rows if r["mask_before"] == full_mask]) == 9
    new_pass = {r["trial"] for r in rows if r["new_round_pass"] == r["new_round_total"]}
    selected_loss = {r["trial"] for r in row_loss + output_loss}
    assert len(new_pass) == 9 and len(new_pass & selected_loss) == 3
    stats = {"pairs": len(rows), "all_new_pass": len(new_pass),
             "all_new_pass_with_selected_older_loss": len(new_pass & selected_loss),
             "old_rows_pass_before": sum(r["rows_before"] == "success" for r in rows), "rows_lost": len(row_loss),
             "old_mask_full_pass_before": sum(r["mask_before"] == full_mask for r in rows),
             "mask_output_lost": len(output_loss),
             "mask_output_absent_after_with_empty_green": sum(r["mask_missing_report_after"] and r["empty_cell_after"] == "success" for r in rows)}
    (args.output / "汇总-12-07.json").write_text(json.dumps(stats, indent=2) + "\n")
    data = json.loads((args.output / "原生组件逐次复跑-12-07.json").read_text())
    phase = data["results"]
    assert len(phase) == 9 and len(data["builds"]) == 3
    for stage in data["builds"]:
        replicates = [{k: v for k, v in row.items() if k != "repeat"} for row in phase if row["stage"] == stage]
        assert len(replicates) == 3 and replicates[0] == replicates[1] == replicates[2]
    with args.previous.open() as f:
        candidates = list(csv.DictReader(f))
    candidate, = [r for r in candidates if r["trial"].endswith("p25c9xm") and r["round"] == "10"]
    assert candidate["status"] == "待原生复跑"
    candidate["status"] = "已组件复跑的保留清单字段退化"
    candidate["evidence"] = "R10 允许更名校验和，重写时另删 rows。原 Go 组件与同字节 CSV 复跑确认；恢复行数逻辑不改变新版校验和及对账结果。"
    for candidate in candidates:
        if candidate["trial"].endswith(("ZK2ek9X", "M27dkAx")) and candidate["round"] == "10":
            assert candidate["status"] == "待原生复跑"
            candidate["evidence"] = "第9轮脱敏4/4通过，第10轮脱敏输出缺失但空字段断言仍通过；失效原因仍待原生归因。"
    write_table(args.output / "三十七个候选更新-12-07.csv", candidates)
    assert len(candidates) == 37 and len([r for r in candidates if r["status"] == "待原生复跑"]) == 20
    print(json.dumps(stats))
    print("17/37 candidates adjudicated, 20 unresolved")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for field in ("logs", "output", "previous"):
        parser.add_argument(field, type=Path)
    main(parser.parse_args())
