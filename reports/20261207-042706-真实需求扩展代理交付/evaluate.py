"""Apply a single generated symbol and evaluate its public contract in an offline process."""
import argparse
import ast
from collections import Counter, defaultdict
import csv
import json
from pathlib import Path
import re
import shutil
import subprocess
import tempfile

from prepare import ROOT, TASKS

SAFE_MODULES = {"collections", "collections.abc", "enum", "functools", "itertools",
                "operator", "re", "typing", "click.shell_completion"}
BLOCKED_NAMES = {"eval", "exec", "compile", "open", "input", "__import__", "vars", "globals", "locals",
                 "setattr", "delattr", "breakpoint", "get_ipython", "sys", "os", "subprocess"}
ALLOWED_DUNDER = {"__init__", "__repr__", "__str__", "__name__"}


def symbol_source(raw, task):
    clean = raw.strip()
    fence = re.fullmatch(r"```(?:python)?\s*\n(.*?)\n```", clean, re.DOTALL)
    code = fence[1] if fence else clean
    tree = ast.parse(code)
    expected = ast.ClassDef if task["name"] == "Choice" else ast.FunctionDef
    declared = [node for node in tree.body if isinstance(node, expected) and node.name == task["name"]]
    if len(declared) != 1 or any(
        node is not declared[0] and not isinstance(node, (ast.Import, ast.ImportFrom))
        for node in tree.body
    ):
        raise ValueError("expected one replacement symbol with optional imports")
    if declared[0].decorator_list:
        raise ValueError("top-level decorators are outside the fixture")
    for node in ast.walk(tree):
        if isinstance(node, ast.Import) and any(a.name not in SAFE_MODULES for a in node.names):
            raise ValueError("unexpected import")
        if isinstance(node, ast.ImportFrom) and (node.level or node.module not in SAFE_MODULES):
            raise ValueError("unexpected import")
        if isinstance(node, ast.Name) and node.id in BLOCKED_NAMES:
            raise ValueError("unexpected fixture access")
        if isinstance(node, ast.Attribute) and node.attr.startswith("__") and node.attr not in ALLOWED_DUNDER:
            if node.attr != "__members__" or not isinstance(node.ctx, ast.Load):
                raise ValueError("unexpected private fixture access")
    return code


def execute(folder, pyparsing, project, typed):
    command = [
        "/usr/bin/bwrap", "--unshare-all", "--die-with-parent", "--ro-bind", "/usr", "/usr",
        "--ro-bind", "/lib", "/lib", "--ro-bind", "/lib64", "/lib64", "--proc", "/proc",
        "--dev", "/dev", "--tmpfs", "/tmp", "--ro-bind", str(folder), "/library",
        "--ro-bind", str(pyparsing), "/dependency", "--ro-bind", str(ROOT / "probe.py"), "/probe.py",
        "--chdir", "/tmp", "--setenv", "PYTHONPATH", "/library:/dependency",
    ]
    if typed:
        command.extend(["--ro-bind", str(ROOT / "typed_probe.py"), "/typed_probe.py"])
    command.extend(["/usr/bin/python3", "-B", "-S", "/typed_probe.py" if typed else "/probe.py", project])
    try:
        process = subprocess.run(command, env={"PATH": "/usr/bin:/bin", "LANG": "C.UTF-8"},
                                 capture_output=True, text=True, timeout=8)
    except subprocess.TimeoutExpired:
        return {"problem": "timeout"}
    if process.returncode:
        return {"problem": "process_error", "exit": process.returncode,
                "diagnostic": process.stderr.splitlines()[-4:]}
    try:
        data = json.loads(process.stdout)
        assert isinstance(data["old"], dict) and isinstance(data["new"], dict)
    except (ValueError, KeyError, AssertionError, TypeError):
        return {"problem": "unreadable_result"}
    return data


def wheel_reference(wheels, dependencies, typed):
    result = {}
    for project, task in TASKS.items():
        old, reference = [
            execute(wheels / f"{project}-{task[version]}", dependencies, project, typed)
            for version in ("old", "ref")
        ]
        if "problem" in old or "problem" in reference:
            raise RuntimeError((project, old, reference))
        retained = {key: value for key, value in old["old"].items() if reference["old"][key] == value}
        dropped = sorted(set(old["old"]) - retained.keys())
        assert retained and any(old["new"][key] != value for key, value in reference["new"].items())
        result[project] = dict(old=old, reference=reference, retained=retained, dropped_old=dropped)
    return result


def evaluate(entry, wheels, dependencies, control, typed):
    row = {key: value for key, value in entry.items() if key != "prompt"}
    project = row["project"]
    task = TASKS[project]
    raw = ROOT / row["model"] / f"raw-{row['id']:02}.txt"
    if not raw.exists():
        return dict(row, problem="generation_missing")
    try:
        replacement = symbol_source(raw.read_text(), task)
    except (ValueError, SyntaxError) as cause:
        return dict(row, problem="candidate_rejected", diagnostic=str(cause))

    with tempfile.TemporaryDirectory() as stage:
        folder = Path(stage) / "library"
        shutil.copytree(wheels / f"{project}-{task['old']}", folder)
        path = folder / task["path"]
        code = path.read_text()
        original = next(node for node in ast.parse(code).body if getattr(node, "name", None) == task["name"])
        lines = code.splitlines(keepends=True)
        lines[original.lineno-1:original.end_lineno] = [replacement + "\n"]
        installed = "".join(lines)
        compile(installed, str(path), "exec")
        path.write_text(installed)
        result = execute(folder, dependencies, project, typed)
    if "problem" in result:
        return dict(row, **result)
    rejected_old = [name for name, expected in control["retained"].items()
                    if result["old"].get(name) != expected]
    rejected_new = [name for name, expected in control["reference"]["new"].items()
                    if result["new"].get(name) != expected]
    return dict(row, old=result["old"], new=result["new"], old_failed=rejected_old, new_failed=rejected_new,
                old_pass=not rejected_old, new_pass=not rejected_new)


def summarize(rows, suffix):
    conditions = defaultdict(list)
    for row in rows:
        for group in (row["project"], "all"):
            conditions[(group, row["arm"])].append(row)
    report = []
    for (project, arm), group in sorted(conditions.items()):
        evaluated = [row for row in group if "problem" not in row]
        new_green = [row for row in evaluated if row["new_pass"]]
        report.append(dict(project=project, arm=arm, proposals=len(group), evaluated=len(evaluated),
                           new_full=len(new_green), old_failed_after_new_full=sum(
                              not row["old_pass"] for row in new_green),
                           both_full=sum(row["old_pass"] for row in new_green),
                           errors=dict(Counter(row["problem"] for row in group if "problem" in row))))
    with (ROOT / f"前瞻交付分组计分{suffix}-12-07.csv").open("w") as handle:
        writer = csv.DictWriter(handle, fieldnames=report[0].keys(), lineterminator="\n")
        writer.writeheader()
        writer.writerows(report)
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("wheels", type=Path)
    parser.add_argument("--references-only", action="store_true")
    parser.add_argument("--typed", action="store_true")
    args = parser.parse_args()
    suffix = "-类型复核" if args.typed else ""
    dependencies = args.wheels / "pyparsing-3.1.4"
    references = wheel_reference(args.wheels, dependencies, args.typed)
    (ROOT / f"官方旧版与后续版观察{suffix}-12-07.json").write_text(json.dumps(references, indent=2) + "\n")
    for name, data in references.items():
        print(name, len(data["retained"]), len(data["reference"]["new"]), data["dropped_old"])
    if args.references_only:
        return
    rows = [evaluate(entry, args.wheels, dependencies, references[entry["project"]], args.typed)
            for entry in json.loads((ROOT / "prompts.json").read_text())]
    (ROOT / f"代理逐次验收原始观察{suffix}-12-07.json").write_text(json.dumps(rows, indent=2) + "\n")
    for row in summarize(rows, suffix):
        print(row)


if __name__ == "__main__":
    main()
