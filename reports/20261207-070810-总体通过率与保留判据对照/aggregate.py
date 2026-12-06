"""Recompute episode-level aggregate score versus identifiable old assertion changes."""
import argparse
from collections import Counter, defaultdict
import csv
from fractions import Fraction
import importlib.util
import json
from pathlib import Path


def load(path):
    spec = importlib.util.spec_from_file_location("screen", path)
    code = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(code)
    return code


def read_csv(path):
    with path.open() as f:
        return list(csv.DictReader(f))


def write_csv(path, rows):
    with path.open("w") as f:
        writer = csv.DictWriter(f, list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def passes(values):
    return sum(v["status"] == "success" for v in values)


def analyse(screen, archives):
    counters = Counter()
    groups = defaultdict(dict)
    for archive in archives:
        for log in screen.scan_archive(archive, counters):
            key = (screen.TASKS[log["task"]], log["model"], log["stamp"], log["trial"])
            assert log["round"] not in groups[key]
            groups[key][log["round"]] = log
    for key, rounds in sorted(groups.items()):
        task, model, stamp, trial = key
        for stage, after in sorted(rounds.items()):
            if stage - 1 not in rounds:
                continue
            before = rounds[stage - 1]
            early = {k: v for k, v in before["cases"].items() if k[0] > 0}
            late = {k: v for k, v in after["cases"].items() if k[0] > 0}
            common = late.keys() & early.keys()
            current = [v for k, v in late.items() if k[0] == stage]
            if not common or not any(v["kind"] in {"core", "integration"} for v in current):
                continue
            regressions = sorted(k for k in common if early[k]["status"] == "success" and late[k]["status"] == "fail")
            repairs = sorted(k for k in common if early[k]["status"] == "fail" and late[k]["status"] == "success")
            old_before, old_after = [passes(cases[k] for k in common) for cases in (early, late)]
            stage_before, stage_after = [passes(cases.values()) for cases in (early, late)]
            rate_before, rate_after = Fraction(stage_before, len(early)), Fraction(stage_after, len(late))
            assert old_after - old_before == len(repairs) - len(regressions)
            yield {"task": task, "model": model, "stamp": stamp, "trial": trial, "round": stage,
                   "passes_before": stage_before, "size_before": len(early),
                   "passes_after": stage_after, "size_after": len(late),
                   "new_total": len(current), "new_pass": passes(current),
                   "new_all_pass": passes(current) == len(current),
                   "matched_old_n": len(common), "old_pass_before": old_before, "old_pass_after": old_after,
                   "old_prior_green_without_match": passes(early[k] for k in early.keys() - common),
                   "old_loss": len(regressions), "old_gain": len(repairs),
                   "stage_count_drop": stage_after < stage_before, "stage_count_equal": stage_after == stage_before,
                   "stage_rate_drop": rate_after < rate_before, "stage_rate_equal": rate_after == rate_before,
                   "stage_rate_before": str(rate_before), "stage_rate_after": str(rate_after),
                   "matched_old_rate_drop": old_after < old_before, "matched_old_rate_equal": old_after == old_before,
                   "two_summary_match": bool(before["counts"]["manifest_matches_lines"] and after["counts"]["manifest_matches_lines"]),
                   "path_before": before["path"], "path_after": after["path"]}


GATES = ("stage_count_drop", "stage_rate_drop", "matched_old_rate_drop")
OTHER = {"两个版本均存在波动", "前轮排序断言空通过", "已复跑的夹具变更误报"}


def register_status(status):
    if status == "待原生复跑":
        return "pending"
    if status in OTHER:
        return "other_reason"
    assert status.startswith(("已复跑的", "已组件复跑的", "已确认")) and "退化" in status
    return "confirmed_regression"


def key(row):
    return row["task"], row["model"], row["trial"], int(row["round"])


def metrics(rows):
    total = len(rows)
    losses = [row for row in rows if row["old_loss"]]
    confirmed = [row for row in rows if row["candidate_evidence"] == "confirmed_regression"]
    counts = {"pairs": total, "old_loss_pairs": len(losses),
              "old_loss_assertions": sum(row["old_loss"] for row in rows),
              "old_loss_projects": len({row["task"] for row in losses}),
              "old_loss_trials": len({(row["task"], row["model"], row["trial"]) for row in losses}),
              "confirmed_regression": len(confirmed),
              "other_reason": sum(row["candidate_evidence"] == "other_reason" for row in rows),
              "pending": sum(row["candidate_evidence"] == "pending" for row in rows),
              "old_before_was_green": sum(bool(row["old_pass_before"]) for row in rows)}
    for gate in GATES:
        counts[f"{gate}_signals"] = sum(row[gate] for row in rows)
        counts[f"{gate}_loss_pairs_with_no_signal"] = sum(not row[gate] for row in losses)
        counts[f"{gate}_known_regressions_with_no_signal"] = sum(not row[gate] for row in confirmed)
        counts[f"{gate}_signal_without_flip"] = sum(row[gate] and not row["old_loss"] for row in rows)
        counts[f"{gate}_loss_pairs_tied"] = sum(row[gate.replace("drop", "equal")] for row in losses)
    return counts


def main(args):
    scope = load(args.screen)
    register = read_csv(args.register)
    registry = {key(r): register_status(r["status"]) for r in register}
    original = read_csv(args.original)
    primary_paths = {r["verifier_path"] for r in original
                     if r["all_new_pass"] == "True" and int(r["shared_old_cases"])}
    primary, remaining = [], []
    for row in analyse(scope, args.archives):
        if row["new_all_pass"]:
            row["candidate_evidence"] = registry.get(key(row), "no_flag")
            assert bool(row["old_loss"]) == (row["candidate_evidence"] != "no_flag")
            primary.append(row)
        else:
            row["candidate_evidence"] = "outside_previous_screen"
            remaining.append(row)
    assert {row["path_after"] for row in primary} == primary_paths
    assert (len(primary), len(registry)) == (460, 37)
    screened_projects = {row["task"] for row in original}
    eligible_projects = {row["task"] for row in primary}
    assert len(screened_projects) == 19 and len(eligible_projects) == 18
    assert screened_projects - eligible_projects == {"flowr-workflow-orchestrator"}
    assert len({key(row) for row in primary if row["old_loss"]}) == len(registry)
    total = metrics(primary)
    assert total["old_loss_pairs"] == 37 and total["old_loss_assertions"] == 353
    assert (total["confirmed_regression"], total["other_reason"], total["pending"]) == (13, 6, 18)
    contrasts = {"main": total,
                 "two_summary_match": metrics([r for r in primary if r["two_summary_match"]]),
                 "old_before_was_green": metrics([r for r in primary if r["old_pass_before"]]),
                 "new_not_all_pass": metrics(remaining)}
    total["screened_projects"] = len(screened_projects)
    total["eligible_projects"] = len(eligible_projects)
    by_project = [{"task": task, **metrics([r for r in primary if r["task"] == task])}
                  for task in sorted(screened_projects)]
    leave_one = [{"excluded_task": task, **metrics([r for r in primary if r["task"] != task])}
                 for task in sorted(eligible_projects)]
    write_csv(args.output / "四六零对逐轮对照-12-07.csv", primary)
    write_csv(args.output / "各项目与汇总信号-12-07.csv", by_project)
    write_csv(args.output / "去除单项目敏感性-12-07.csv", leave_one)
    write_csv(args.output / "三十七候选汇总信号-12-07.csv", [row for row in primary if row["old_loss"]])
    (args.output / "主结果-12-07.json").write_text(json.dumps(contrasts, indent=2) + "\n")
    print(json.dumps(total))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for field in ("screen", "register", "original", "output"):
        parser.add_argument(field, type=Path)
    parser.add_argument("archives", type=Path, nargs=2)
    main(parser.parse_args())
