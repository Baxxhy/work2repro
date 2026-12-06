import argparse
from collections import Counter
import csv
import io
import json
from pathlib import Path
import re
import subprocess
from urllib.parse import unquote


parser = argparse.ArgumentParser(description="Verify manuscript counts against archived evidence.")
parser.add_argument("repository", type=Path)
parser.add_argument("manuscript", type=Path)
args = parser.parse_args()


def git(*command):
    return subprocess.check_output(["git", "-C", args.repository, *command], text=True)


def source(sha, directory, name):
    return git("show", f"{sha}:reports/{directory}/{name}")


aggregate_sha = "9601cd6e2b206d40d35cc21da59dd8758e464447"
aggregate_dir = "20261207-070810-总体通过率与保留判据对照"
aggregate = json.loads(source(aggregate_sha, aggregate_dir, "主结果-12-07.json"))
main = aggregate["main"]
assert (main["screened_projects"], main["eligible_projects"], main["pairs"]) == (19, 18, 460)
assert (main["old_loss_pairs"], main["old_loss_projects"], main["old_loss_trials"]) == (37, 12, 30)
assert main["old_loss_assertions"] == 353
assert (aggregate["two_summary_match"]["pairs"], aggregate["two_summary_match"]["old_loss_pairs"]) == (456, 37)
assert (
    main["stage_rate_drop_known_regressions_with_no_signal"],
    main["stage_count_drop_known_regressions_with_no_signal"],
    main["matched_old_rate_drop_known_regressions_with_no_signal"],
) == (4, 9, 2)

candidate_sha = "2f65720bb4fbfdbcbbad3b213a8bca5851dfcc39"
candidate_dir = "20261207-070241-双模型脱敏失败因果对照"
candidate_csv = source(candidate_sha, candidate_dir, "三十七个候选更新-12-07.csv")
candidates = list(csv.DictReader(io.StringIO(candidate_csv)))
confirmed = [row for row in candidates if row["status"].endswith("退化")]
pending = [row for row in candidates if row["status"] == "待原生复跑"]
assert (len(confirmed), len({row["task"] for row in confirmed}), len(pending)) == (13, 8, 18)
assert len(candidates) - len(confirmed) - len(pending) == 6

milestone_sha = "5d50ca1e50332c93988ea7ed2ccaf35785db3720"
milestone_dir = "20261207-071353-独立里程碑新增与保留验收"
milestones = json.loads(source(milestone_sha, milestone_dir, "两个版本分母与结果-12-07.json"))["main"]
assert (milestones["eligible"], milestones["eligible_trials"], milestones["all_progress_pass"]) == (2192, 190, 807)
assert (
    milestones["all_p2p_pass"],
    milestones["p2p_observed_failure_only"],
    milestones["p2p_missing_only"],
    milestones["p2p_failure_and_missing"],
) == (336, 239, 56, 176)
assert milestones["with_observed_p2p_failure"] == 415
order = json.loads(source(milestone_sha, milestone_dir, "按实际执行顺序复算-12-07.json"))
previous = order["previous_evaluated_passed"]
assert (
    previous["next_all_progress"], previous["next_observed_p2p_failure"],
    previous["next_p2p_missing_only"], previous["next_p2p_clean"],
    previous["repos_with_next_observed_p2p_failure"],
) == (112, 24, 3, 85, 6)
prefix = order["all_earlier_executions_passed"]
assert (prefix["next_all_progress"], prefix["next_observed_p2p_failure"]) == (45, 3)

adjudication_sha = "4facdb6a6dd4e196cae6517342993276f9043533"
adjudication_dir = "20261207-072319-共同回归归因判据复核"
adjudication = json.loads(source(adjudication_sha, adjudication_dir, "共同判据计数-12-07.json"))
assert adjudication["raw_alert"]["other_mechanism"] == {"regression": 6}
assert adjudication["fresh_replay"]["regression"] == {"regression": 12, "no_flip": 1}
assert adjudication["fresh_replay"]["other_mechanism"] == {"unresolved": 3, "regression": 3}
repeated = json.loads(source(adjudication_sha, adjudication_dir, "补测后计数-12-07.json"))
assert repeated == {
    "regression": {"regression": 13},
    "other_mechanism": {"no_flip": 4, "unresolved": 2},
    "no_flip_on_probes": {"no_flip": 3},
}

release_sha = "375b5e970849e7f26a873cc657831871801d32ee"
release_dir = "20261207-072937-Ninja与jq发行链留出验收"
release_csv = source(release_sha, release_dir, "相邻版本判据对照-12-07.csv")
comparisons = list(csv.DictReader(io.StringIO(release_csv)))
assert len(comparisons) == 29
assert len({(row["tool"], row["before"], row["after"]) for row in comparisons}) == 5
assert Counter(row["tool"] for row in comparisons if row["same_old_assertion"] == "lost") == {"ninja": 2, "jq": 2}
runs = json.loads(source(release_sha, release_dir, "两项目逐次原生执行-12-07.json"))["runs"]
assert len(runs) == 123

runtime_sha = "c8ac879bf4a46c0be2e53ea75eb8d0675ffaee69"
runtime_dir = "20261207-062439-验收运行来源证据复跑"
runtime = json.loads(source(runtime_sha, runtime_dir, "三项目逐次运行回执-12-07.json"))
calibration = json.loads(source(runtime_sha, runtime_dir, "打开与实际读取对照-12-07.json"))
assert (len(runtime), len({(row["project"], row["scenario"]) for row in runtime}), len(calibration)) == (44, 11, 8)

manuscript = args.manuscript.read_text()
pinned_links = re.findall(
    r"https://github.com/Baxxhy/work2repro/(?:tree|blob)/([0-9a-f]{40})/([^\s)]+)",
    manuscript,
)
assert pinned_links
for sha, path in set(pinned_links):
    git("cat-file", "-e", f"{sha}:{unquote(path)}")
local_links = re.findall(r"\]\(([^\s():]+\.csv)\)", manuscript)
for relative in local_links:
    assert (args.manuscript.parent / unquote(relative)).is_file(), relative

print("核心数量核验通过。已核对阶段对、候选归因、公开里程碑、配对复跑、发行链和运行回执。")
print(f"固定 Git 链接 {len(set(pinned_links))} 项及相对 CSV 链接 {len(local_links)} 项可解析。")
