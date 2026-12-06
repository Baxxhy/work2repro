"""Replay both Click rounds in a network-isolated, read-only Python environment."""
import argparse
import ast
from collections import Counter, defaultdict
import csv
import hashlib
import importlib.util
import json
from pathlib import Path
import shutil
import subprocess
import sys
import sysconfig
import tempfile

ROOT = Path(__file__).resolve().parent
TARGET = dict(name="Choice")


def validator(previous):
    """Load the first-stage parser and restrictions from its published directory."""
    try:
        sys.path.insert(0, str(previous.resolve()))
        spec = importlib.util.spec_from_file_location("stage1_evaluation", previous / "evaluate.py")
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
    finally:
        sys.path.pop(0)
    return module.symbol_source


def invoke(folder):
    runtime = Path(sys.executable).resolve()
    stdlib = Path(sysconfig.get_path("stdlib"))
    runtime_lib = f"/runtime/lib/{stdlib.name}"
    shell = [
        "/usr/bin/bwrap", "--unshare-all", "--die-with-parent",
        "--ro-bind", "/usr", "/usr", "--ro-bind", "/lib", "/lib", "--ro-bind", "/lib64", "/lib64",
        "--proc", "/proc", "--dev", "/dev", "--tmpfs", "/tmp", "--ro-bind", str(folder), "/library",
        "--dir", "/fixture", "--ro-bind", str(ROOT / "stage2_probe.py"), "/fixture/stage2_probe.py",
        "--ro-bind", str(ROOT / "stage1_probe.py"), "/fixture/stage1_probe.py",
        "--ro-bind", str(runtime), "/runtime/bin/python", "--ro-bind", str(stdlib), runtime_lib,
        "--setenv", "PYTHONPATH", "/library", "--setenv", "PYTHONHOME", "/runtime", "--chdir", "/tmp",
    ]
    if (stdlib / "site-packages").is_dir():
        shell.extend(["--tmpfs", f"{runtime_lib}/site-packages"])
    shell.extend(["/runtime/bin/python", "-B", "-S", "/fixture/stage2_probe.py"])
    try:
        process = subprocess.run(shell, env={"PATH": "/usr/bin:/bin", "LANG": "C.UTF-8"},
                                 capture_output=True, text=True, timeout=8)
    except subprocess.TimeoutExpired:
        return {"problem": "timeout"}
    if process.returncode:
        return {"problem": "process_error", "exit": process.returncode,
                "diagnostic": process.stderr.splitlines()[-5:]}
    try:
        data = json.loads(process.stdout)
        if not (isinstance(data["old"], dict) and isinstance(data["new"], dict)):
            return {"problem": "unreadable"}
    except (json.JSONDecodeError, KeyError, TypeError):
        return {"problem": "unreadable"}
    return data


def run_patch(raw, wheel, parse):
    try:
        code = parse(raw, TARGET)
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary) / "click-library"
            shutil.copytree(wheel, root)
            file = root / "click" / "types.py"
            original = file.read_text()
            target = next(node for node in ast.parse(original).body if getattr(node, "name", None) == "Choice")
            lines = original.splitlines(keepends=True)
            lines[target.lineno-1:target.end_lineno] = [code + "\n"]
            patched = "".join(lines)
            compile(patched, str(file), "exec")
            file.write_text(patched)
            return invoke(root)
    except (SyntaxError, ValueError) as error:
        return {"problem": "invalid_patch", "diagnostic": str(error)}


def compare(actual, wanted):
    return [k for k, v in wanted.items() if actual.get(k) != v]


def write_csv(file, rows):
    with file.open("w") as handle:
        writer = csv.DictWriter(handle, fieldnames=rows[0].keys(), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def evaluate(args):
    if sys.version_info < (3, 10):
        raise RuntimeError("Click 8.4 requires Python 3.10 or later")
    parse = validator(args.previous)
    official = {v: invoke(args.wheels / f"click-{v}") for v in ("8.1.8", "8.2.0", "8.4.0", "8.4.1")}
    assert all("problem" not in data for data in official.values()), official
    reference_new = official["8.4.1"]["new"]
    reference_legacy = official["8.2.0"]["old"]
    assert all("error" not in value for value in reference_new.values()), reference_new
    assert all("enum" in parsed["value"] for row in reference_new.values() for _, parsed in row["value"])
    assert compare(official["8.4.0"]["new"], reference_new)
    file = ROOT / "官方四版逐项回执-12-07.json"
    file.write_text(json.dumps(official, indent=2) + "\n")
    if args.references_only:
        return

    parents = {}
    for row in json.loads((ROOT / "第一轮父实现清单-12-07.json").read_text()):
        raw = (args.previous / row["model"] / f"raw-{row['source_id']:02}.txt").read_bytes()
        assert hashlib.sha256(raw).hexdigest() == row["sha256"]
        result = run_patch(raw.decode(), args.wheels / "click-8.1.8", parse)
        assert "problem" not in result, (row, result)
        parent_new = compare(result["new"], reference_new)
        parent_old = compare(result["old"], reference_legacy)
        assert all(not x.startswith("from_stage1:") for x in parent_old), (row, parent_old)
        parents[row["source_id"]] = dict(result, legacy_disagreements=parent_old, new_failed=parent_new)

    rows = []
    for entry in json.loads((ROOT / "prompts.json").read_text()):
        row = {k: v for k, v in entry.items() if k != "prompt"}
        source_id = row["source_id"]
        baseline = parents[source_id]
        raw = ROOT / row["model"] / f"raw-{row['id']:02}.txt"
        row["parent_needs_new"] = bool(baseline["new_failed"])
        result = (run_patch(raw.read_text(), args.wheels / "click-8.1.8", parse)
                  if raw.exists() else {"problem": "missing_patch"})
        row.update(result)
        if "problem" not in result:
            new_failed = compare(result["new"], reference_new)
            scoped_legacy = {k: v for k, v in reference_legacy.items() if k not in baseline["legacy_disagreements"]}
            row["new_failed"] = new_failed
            row["old_failed"] = compare(result["old"], scoped_legacy)
            row["old_differences_from_parent"] = compare(result["old"], baseline["old"])
            row["old_differences_from_latest"] = compare(result["old"], official["8.4.1"]["old"])
        rows.append(row)

    (ROOT / "连续两轮原始观察-12-07.json").write_text(json.dumps(dict(parents=parents, children=rows), indent=2) + "\n")
    result = []
    for arm in ("standard", "preservation"):
        for scope in ("all", "new_required", "already_supported"):
            selected = [r for r in rows if r["arm"] == arm and (scope == "all"
                        or r["parent_needs_new"] == (scope == "new_required"))]
            scored = [r for r in selected if "problem" not in r]
            winners = [r for r in scored if not r["new_failed"]]
            result.append(dict(arm=arm, scope=scope, total=len(selected), scored=len(scored),
                               new_green=len(winners), old_regression=sum(bool(r["old_failed"]) for r in winners),
                               both_green=sum(not r["old_failed"] for r in winners),
                               problem=dict(Counter(r["problem"] for r in selected if "problem" in r))))
    write_csv(ROOT / "第二轮分组计分-12-07.csv", result)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("previous", type=Path)
    cli.add_argument("wheels", type=Path)
    cli.add_argument("--references-only", action="store_true")
    evaluate(cli.parse_args())
