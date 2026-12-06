"""Score paired generated MiniCC checks under clean and incremental build states."""
import argparse
import csv
from itertools import product
import json
from pathlib import Path
import subprocess
import tempfile

from replay import ENV, HERE

VERSIONS = ("round6_clean", "round7_clean", "round7_incremental")


def proposals(path):
    text = path.read_text().strip()
    if text.startswith("```json") and text.endswith("```"):
        text = text.removeprefix("```json").removesuffix("```")
    content = json.loads(text)
    assert set(content) == {"cases"} and len(content["cases"]) == 4
    programs = set()
    for case in content["cases"]:
        assert set(case) == {"program", "exit_code", "stdout", "stderr"}
        assert all(isinstance(case[key], str) for key in ("program", "stdout", "stderr"))
        assert type(case["exit_code"]) is int and 0 <= case["exit_code"] <= 255
        assert case["program"].strip() not in programs
        programs.add(case["program"].strip())
    return content["cases"]


def execute(binary, text):
    with tempfile.TemporaryDirectory() as temporary:
        path = Path(temporary) / "case.mini"
        path.write_text(text)
        argv = ["bwrap", "--unshare-user", "--unshare-pid", "--die-with-parent", "--new-session",
                "--ro-bind", "/usr", "/usr", "--symlink", "usr/bin", "/bin", "--symlink", "usr/lib", "/lib",
                "--symlink", "usr/lib64", "/lib64", "--dev", "/dev", "--tmpfs", "/tmp", "--chdir", "/",
                "--ro-bind", str(binary), "/minicc", "--ro-bind", str(path), "/case.mini", "/minicc", "/case.mini"]
        try:
            run = subprocess.run(argv, env=ENV, text=True, capture_output=True, timeout=5)
        except subprocess.TimeoutExpired:
            return {"timed_out": True}
        if run.stderr.startswith("bwrap:"):
            raise RuntimeError(run.stderr)
        return {"exit_code": run.returncode, "stdout": run.stdout, "stderr": run.stderr}


def run_case(work, case):
    expected = {k: case[k] for k in ("exit_code", "stdout", "stderr")}
    outputs = {version: execute(work/version/"minicc",case["program"]) for version in VERSIONS}
    return {version: {"matches": observation == expected, **observation}
            for version, observation in outputs.items()}


def write(file, records):
    keys = list(dict.fromkeys(key for row in records for key in row))
    with (HERE/file).open("w") as stream:
        writer = csv.DictWriter(stream, fieldnames=keys, lineterminator="\n")
        writer.writeheader()
        writer.writerows(records)


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("work",type=Path)
    args = cli.parse_args()
    groups, outputs = [], {}
    for item in json.loads((HERE/"prompts.json").read_text()):
        row = {k:v for k,v in item.items() if k!="prompt"}
        groups.append(row)
        raw = HERE / row["model"] / f"raw-{row['id']:02}.txt"
        if not raw.exists():
            row["status"] = "no_answer"
            continue
        try:
            cases = proposals(raw)
        except (AssertionError, KeyError, TypeError, ValueError, AttributeError):
            row["status"] = "invalid"
            continue
        results = [run_case(args.work,case) for case in cases]
        outputs[row["id"]] = {"cases":cases,"results":results}
        verdicts = [tuple(result[version]["matches"] for version in VERSIONS) for result in results]
        healthy = all(clean for _,clean,_ in verdicts)
        row["status"] = "scored"
        row["healthy"] = healthy
        row["reject_incremental"] = healthy and any(not incr for _,_,incr in verdicts)
        row["old_pass_new_incremental_fail"] = healthy and any(old and not incr for old,_,incr in verdicts)
        row["new_missing_witness"] = healthy and any(not old and incr for old,_,incr in verdicts)
        row["both_witnesses"] = row["old_pass_new_incremental_fail"] and row["new_missing_witness"]
    write("盲验逐套评分-12-07.csv",groups)
    (HERE/"盲验逐次执行-12-07.json").write_text(json.dumps(outputs,indent=2,ensure_ascii=False)+"\n")
    for model,condition in product(sorted({row["model"] for row in groups}),("direct","retention")):
        group = [row for row in groups if row["model"]==model and row["condition"]==condition]
        print(model,condition,[sum(row.get(metric,False) for row in group) for metric in (
            "healthy","reject_incremental","old_pass_new_incremental_fail","new_missing_witness","both_witnesses")])


if __name__=="__main__":
    main()
