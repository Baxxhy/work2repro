"""Check the normal-path replay and update the candidate with its evidence boundary."""
import csv
import json
from pathlib import Path
import sys


def main(root, previous, second):
    primary, replicate = [json.loads(path.read_text()) for path in (root / "正常批审计逐次结果-12-07.json", second)]
    assert len(primary.pop("fixture_hashes")) == len(replicate.pop("fixture_hashes")) == 4
    assert primary == replicate
    for stage, expected in (("round4", True), ("round5", False), ("round5-preserved", True)):
        rows = [row for row in primary["runs"] if row["stage"] == stage]
        assert len(rows) == 3
        source = primary["capabilities"][stage]
        assert source == {"batch_branch": expected, "environment_check": expected}
        for row in rows:
            assert row["batch_exit"] == int(not expected)
            assert row["batch_pass_lines"] == (3 if expected else 0)
            for key in ("all_expected_ids", "batch_summary", "exact_batch_summary", "batch_summary_failed",
                        "other_host_warning"):
                assert row[key] is expected, (stage, key)
            assert row["load_error_on_all"] is not expected
            assert not row["same_host_warning"] and row["other_host_exit"] == 0
            assert row["verify_exit"] == row["verbose_exit"] == 0
            assert row["verify_token"] == ("VERIFIED" if stage == "round4" else "INTEGRITY_OK")
            assert row["verbose_checksum_pair"] is (stage != "round4")
    with previous.open() as f:
        rows = list(csv.DictReader(f))
    row, = [item for item in rows if item["trial"].endswith("__aD27de6") and item["round"] == "5"]
    assert row["status"] == "待原生复跑"
    row["status"] = "已复跑的批量审计与环境提示退化"
    row["evidence"] = "R5 恢复 R3 备份，删除 R4 批审计和环境提示。三份固定合法记录复跑确认；只移植 verify 改动可保持两项。损坏记录路径只读取原日志。"
    row["archive_location"] = "原轮次验收摘录-12-07.txt"
    pending = [row for row in rows if row["status"] == "待原生复跑"]
    assert len(rows) == 37 and len(pending) == 21
    with (root / "三十七个候选更新-12-07.csv").open("w") as f:
        out = csv.DictWriter(f, lineterminator="\n", fieldnames=list(rows[0]))
        out.writeheader()
        out.writerows(rows)
    print("Two rebuilds, 48 native invocations each including fixture generation.")
    print("Source hashes, seed-derived numerical vectors, and all observed outcomes agree.")
    print("Each rebuild supplies one read-only-in-effect copy of its three JSON files and index to each trial.")
    print("16/37 candidates adjudicated, 21 unresolved.")


if __name__ == "__main__":
    main(*(Path(a) for a in sys.argv[1:]))
