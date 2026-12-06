"""Extract focused evidence from pinned archive files without executing agent commands."""
import argparse
import csv
import hashlib
import json
from pathlib import Path
import re

from audit_logs import ROOT, write_csv

TARGETS = {"kimi-k2.6": 21, "qwen3.7-max": 7}


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def results(step):
    return "\n".join(part["content"] for part in step["observation"]["results"])


def extract(root):
    project = root / "evocodebench_wtraj/theme_d10_w2_ml_ai_mlops_brownfield_modification"
    sources = []
    traces = {}
    for path in sorted(project.glob("steps/round-*/tests/test.sh")):
        blob = path.read_bytes()
        match = re.search(r"(?ms)^# T39 -- history sorted descending\n.*?^fi\n", blob.decode())
        if match:
            sources.append(dict(stage=path.parts[-3], archive_path=str(path.relative_to(root)),
                                sha256=digest(blob), check_sha256=digest(match[0].encode()),
                                check=match[0]))
    assert len(sources) == 7 and len({entry["check_sha256"] for entry in sources}) == 1
    for path in sorted(project.rglob("trajectory.json")):
        if path.parts[-3] != "round-6" or path.parts[-7] not in TARGETS:
            continue
        model = path.parts[-7]
        blob = path.read_bytes()
        steps = json.loads(blob)["steps"]
        lines = results(steps[TARGETS[model]]).splitlines()
        evidence = dict(archive_path=str(path.relative_to(root)), sha256=digest(blob),
                        step_index=TARGETS[model])
        if model.startswith("kimi"):
            command = steps[21]["tool_calls"][0]["arguments"]["keystrokes"].strip()
            starts = re.findall(r'^    "start_time": "([^"]+)",$', "\n".join(lines), re.MULTILINE)
            assert command == "./nexus pipeline history test-pipeline" and len(starts) == 2
            evidence.update(command=command, top_level_start_times=starts)
        else:
            comparator = next(line.strip() for line in lines if "StartTime.Before(" in line)
            assert comparator == "return runs[i].StartTime.Before(*runs[j].StartTime)"
            cmd = steps[18]["tool_calls"][0]["arguments"]["keystrokes"]
            assert "runs, err := listRuns()" in cmd and "filtered = append(filtered, run)" in cmd
            assert "sort." not in cmd
            evidence.update(comparator=comparator, patch_step_index=18,
                            filter_operations=["runs, err := listRuns()", "filtered = append(filtered, run)"])
        traces[model] = evidence
    assert set(traces) == TARGETS.keys()
    return dict(verifier=sources, traces=traces)


def update_candidate_register(previous):
    classified = {"theme_d10_w2_ml_ai_mlops_brownfi__YmcDVzu",
                  "theme_d10_w2_ml_ai_mlops_brownfi__n4H6Mg2"}
    matches = 0
    entries = list(csv.DictReader(previous.open()))
    for row in entries:
        if row["trial"] in classified and row["round"] == "6":
            matches += 1
            row["status"] = "前轮排序断言空通过"
            row["evidence"] = "第5轮命令失败且排序断言通过，第6轮命令可用且排序失败"
            row["archive_location"] = "轨迹与判据证据-12-07.json"
    assert matches == 2
    write_csv(ROOT / "三十七个候选更新-12-07.csv", entries)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive_extract", type=Path)
    parser.add_argument("previous_candidates", type=Path)
    args = parser.parse_args()
    data = extract(args.archive_extract)
    (ROOT / "轨迹与判据证据-12-07.json").write_text(json.dumps(data, indent=2) + "\n")
    update_candidate_register(args.previous_candidates)


if __name__ == "__main__":
    main()
