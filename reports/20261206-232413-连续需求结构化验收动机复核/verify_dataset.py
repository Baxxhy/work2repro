"""Audit the pilot manifest against observations in each archived task."""

import csv
import hashlib
from pathlib import Path

from score import HISTORICAL, ROOT, index_runs, read_json, score_nav


def rows(path):
    with path.open(newline="") as stream:
        return list(csv.DictReader(stream))


def matching(records, **fields):
    return [item for item in records if all(item[key] == value for key, value in fields.items())]


def validate(task, evidence):
    if task == "Navidrome":
        assert len(evidence) == 12
        for row in evidence:
            assert all(row[key] == "True" for key in ("one_track", "folder", "stars", "rating", "playlist", "album_star"))
        assert sum(row["album_id_changed"] == "True" for row in evidence) == 4
        assert sum(row["old_state_confirmed"] == "True" for row in evidence) == 6
        manual = index_runs(HISTORICAL / "人工对照原生结果-12-06.json")
        proper = score_nav(91, read_json(HISTORICAL / "manual/pred-91.json"), manual)
        assert proper["phase"] == "success"
    elif task == "ripgrep":
        assert len(evidence) == 7
        assert all(row["normal"] == row["official"] == row["expected"] for row in evidence)
        assert sum(row["normal"] != row["mutant"] for row in evidence) == 2
    elif task == "JobForge":
        assert not matching(evidence, binary="round7", status="fail")
        assert matching(evidence, binary="lost_schedule", status="fail")
        assert len(matching(evidence, binary="lost_schedule", origin="round-7", status="success")) == 19
    elif task == "Flowr":
        assert matching(evidence, binary="round2", verifier_round="2", total="75", fail="0")
        assert matching(evidence, binary="no_parallel_cap", verifier_round="1", fail="1")
        assert matching(evidence, binary="no_parallel_cap", verifier_round="2", fail="0")
        assert matching(evidence, binary="no_cpu_cap", verifier_round="2", fail="2")
    elif task == "EventQ":
        assert matching(evidence, observation="combined", normal_accept="30", old_summary_only_reject="8",
                        policy_rewrites_state_reject="10")
    elif task == "MiniCC":
        assert sum(int(row["pass"]) for row in matching(evidence, binary="round8")) == 88
        assert sum(int(row["pass"]) for row in matching(evidence, binary="object_snapshot")) == 88
        assert matching(evidence, binary="array_snapshot", round="8", fail="1")
    elif task == "WooCommerce":
        assert len(evidence) == 16
        assert all(row["fixed"] == row["policy"] for row in evidence)
        assert len([row for row in evidence if row["old"] != row["fixed"]]) == 1
    else:
        raise ValueError(task)


def main():
    manifest = rows(ROOT / "数据集清单-12-06.csv")
    assert len({entry["task"] for entry in manifest}) == len(manifest)
    assert [sum(row["role"] == role for row in manifest) for role in (
        "real_release_pilot", "controlled_diagnostic", "historical_failure_diagnostic")] == [2, 4, 1]
    with (ROOT / "数据工件校验-12-06.csv").open("w", newline="") as stream:
        writer = csv.writer(stream, lineterminator="\n")
        writer.writerow(("task", "artifact", "evidence_rows", "artifact_sha256", "entry_sha256"))
        for entry in manifest:
            archive = ROOT.parent / entry["archive"]
            path = archive / entry["calibration"]
            evidence = rows(path)
            validate(entry["task"], evidence)
            entry_point = archive / entry["execution_entry"]
            writer.writerow((entry["task"], path.name, len(evidence), hashlib.sha256(path.read_bytes()).hexdigest(),
                             hashlib.sha256(entry_point.read_bytes()).hexdigest()))


if __name__ == "__main__":
    main()
