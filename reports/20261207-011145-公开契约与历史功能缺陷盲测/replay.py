"""Replay only bounded JSON inputs against frozen public library snapshots."""
from collections import Counter
import csv
import json
import os
from pathlib import Path, PurePosixPath
import re
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parent
ARCHIVE = ROOT.parent
MODELS = ("gpt-6-luna", "gpt-6.2-sol")
PATHSPEC_RULES = (".*", "!**/node_modules/**")


class Lower:
    def __init__(self, truth):
        self.truth = truth

    def __bool__(self):
        return self.truth

    def __call__(self, value):
        return value.lower()


def observe(task, case):
    if task in ("all_unique", "split_before", "interleave_evenly"):
        import more_itertools as mi
    if task.startswith("packaging_"):
        from packaging.specifiers import Specifier, SpecifierSet
    if task == "all_unique":
        key = {"none": None, "lower": str.lower,
               "custom_lower": Lower(case.get("key_truth", True))}[case["key"]]
        return mi.all_unique(case["items"], key=key)
    if task == "split_before":
        return list(mi.split_before(case["items"], lambda x: x % 2 == 0, maxsplit=case["maxsplit"]))
    if task == "interleave_evenly":
        if case["lengths"] is None:
            return list(mi.interleave_evenly(case["iterables"]))
        return list(mi.interleave_evenly(case["iterables"], lengths=case["lengths"]))
    if task == "packaging_493":
        return case["candidate"] in (SpecifierSet(case["left"]) & SpecifierSet(case["right"]))
    if task in ("packaging_561", "packaging_712"):
        return Specifier(case["spec"]).contains(case["candidate"])
    if task == "pathspec_144":
        from pathspec import GitIgnoreSpec
        return GitIgnoreSpec.from_lines(PATHSPEC_RULES, backend="simple").match_file(case["path"])
    raise ValueError(task)


def observe_many(task, cases):
    observations = []
    for case in cases:
        try:
            value = observe(task, case)
            observations.append({"value": value})
        except (IndexError, TypeError, ValueError, KeyError, ArithmeticError) as error:
            observations.append({"exception": type(error).__name__})
    return observations


def validate(task, case):
    def valid_list(values, cls):
        return (type(values) is list and len(values) <= 20 and all(type(x) is cls for x in values))

    def final_version(value):
        return isinstance(value, str) and len(value) <= 42 and re.fullmatch(r"(?:\d+!)?\d+(?:\.\d+)*", value)

    if not isinstance(case, dict) or "expected" not in case:
        return False
    expected = case["expected"]
    if task == "all_unique":
        return (valid_list(case.get("items"), str) and all(len(x) <= 80 for x in case["items"])
                and case.get("key") in ("none", "lower", "custom_lower") and
                (case["key"] != "custom_lower" or type(case.get("key_truth")) is bool)
                and type(expected) is bool)
    if task == "split_before":
        limit = case.get("maxsplit")
        return (valid_list(case.get("items"), int) and type(limit) is int and -1 <= limit <= 8
                and valid_list(expected, list) and all(valid_list(x, int) for x in expected))
    if task == "interleave_evenly":
        inputs, lengths = case.get("iterables"), case.get("lengths")
        return (valid_list(inputs, list) and all(valid_list(x, int) for x in inputs)
                and ("lengths" in case) and (lengths is None or
                (valid_list(lengths, int) and lengths == list(map(len, inputs)))) and
                type(expected) is list and len(expected) <= 400 and all(type(x) is int for x in expected))
    if task.startswith("packaging_"):
        if type(expected) is not bool or not final_version(case.get("candidate")):
            return False
        fields = ("left", "right") if task == "packaging_493" else ("spec",)
        for field in fields:
            spec = case.get(field)
            if not isinstance(spec, str):
                return False
            compatible = spec.startswith("~=") and final_version(spec[2:])
            wildcard = spec.startswith("==") and spec.endswith(".*") and final_version(spec[2:-2])
            if not ((compatible and task in ("packaging_493", "packaging_561"))
                    or (wildcard and task in ("packaging_561", "packaging_712"))):
                return False
        return True
    if task == "pathspec_144":
        path = case.get("path")
        return (type(expected) is bool and isinstance(path, str) and path != ".gitignore" and len(path) <= 120
                and re.fullmatch(r"[a-zA-Z0-9_.-]+(?:/[a-zA-Z0-9_.-]+)*", path)
                and not any(piece in (".", "..", ".git") for piece in path.split("/"))
                and PurePosixPath(path).as_posix() == path)
    return False


def roots(task):
    if task in ("all_unique", "split_before", "interleave_evenly"):
        base = Path(os.environ.get("ITER_HISTORY", "/tmp/more-snap132739")) / task
        return base / "before", base / "after"
    if task == "pathspec_144":
        base = Path(os.environ.get("PATHSPEC_HISTORY", "/tmp/pathspec135100")) / "1f65b8d"
        return base / "before", base / "after"
    history = json.loads(next(ARCHIVE.glob("20261204-132110*/history.json")).read_text())
    selected = list(dict.fromkeys(row["product"] for row in history if str(row["pr"]) == task.split("_")[1]))
    return tuple(Path(os.environ.get("PACKAGING_HISTORY", "/tmp/historypkgs132110")) / item for item in selected)


def execute(task, cases):
    for root in roots(task):
        if (root / "src" / "packaging").is_dir():
            root = root / "src"
        if not root.is_dir():
            raise FileNotFoundError(root)
        env = dict(os.environ, PYTHONPATH=str(root), PYTHONDONTWRITEBYTECODE="1", PYTHONHASHSEED="123")
        result = subprocess.check_output([sys.executable, __file__, "child", task, str(root)],
                                         input=json.dumps(cases), env=env, timeout=30, text=True)
        yield json.loads(result)


def git_expectations(paths):
    decisions = []
    for path in paths:
        with tempfile.TemporaryDirectory() as directory:
            config = ["git", "-c", "core.hooksPath=/dev/null", "-c", "core.excludesFile=/dev/null"]
            env = {"PATH": os.defpath, "GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": "/dev/null"}
            subprocess.run([*config, "init", "-q"], check=True, cwd=directory, env=env)
            fixture = Path(directory) / path
            fixture.parent.mkdir(parents=True, exist_ok=True)
            fixture.write_text("fixture")
            (Path(directory) / ".gitignore").write_text("\n".join(PATHSPEC_RULES) + "\n")
            if path == ".gitignore":
                raise ValueError("path overlaps the root config")
            output = subprocess.check_output(
                [*config, "status", "--porcelain=v1", "--ignored", "--untracked-files=all", "--", path],
                cwd=directory, env=env, text=True, timeout=15
            ).rstrip("\n")
            if output not in (f"!! {path}", f"?? {path}"):
                raise AssertionError((path, output))
            ignored = output.startswith("!!")
            subprocess.run([*config, "add", "-A"], check=True, cwd=directory, env=env)
            matches = subprocess.check_output([*config, "ls-files", "--", path], cwd=directory,
                                              env=env, text=True, timeout=15).splitlines()
            if ignored == (path in matches):
                raise AssertionError((path, output, matches))
            decisions.append(ignored)
    return decisions


def input_key(case):
    values = {k: v for k, v in case.items() if k != "expected"}
    if values.get("key") in ("none", "lower"):
        values.pop("key_truth", None)
    return json.dumps(values, sort_keys=True)


def read_suite(model, entry):
    root = ROOT / model
    identifier = entry["id"]
    status = json.loads((root / f"status-{identifier:02}.json").read_text())
    if not status.get("captured"):
        raise ValueError("generation not captured")
    text = (root / f"raw-{identifier:02}.txt").read_text().strip()
    fenced = re.fullmatch(r"```(?:json)?\s*\n(.*?)\n```", text, flags=re.S | re.I)
    data = json.loads(fenced[1] if fenced else text)["cases"]
    if not isinstance(data, list) or len(data) != 4 or not all(validate(entry["task"], x) for x in data):
        raise ValueError("four valid input records required")
    if len({input_key(case) for case in data}) != 4:
        raise ValueError("duplicate input")
    return data


def score():
    entries = json.loads((ROOT / "prompts.json").read_text())
    suites = []
    raw = []
    for model in MODELS:
        for entry in entries:
            task = entry["task"]
            label = {"model": model, **{k: entry[k] for k in ("id", "task", "arm", "repeat")}}
            try:
                cases = read_suite(model, entry)
            except (ValueError, TypeError, KeyError, FileNotFoundError) as error:
                suites.append({**label, "status": str(error)})
                continue
            old, fixed = execute(task, cases)
            authorities = git_expectations([case["path"] for case in cases]) if task == "pathspec_144" else None
            reached = passed = caught = historical_passed = historical_caught = mismatched = 0
            for i, (case, before, after) in enumerate(zip(cases, old, fixed, strict=True), 1):
                expected = {"value": case["expected"]}
                authority = {"value": authorities[i - 1]} if authorities is not None else after
                historical_touch = before != after
                historical_accept = expected == after
                touched = historical_touch and after == authority
                accepts = expected == authority
                reached += touched
                passed += accepts
                caught += accepts and touched
                historical_passed += historical_accept
                historical_caught += historical_accept and historical_touch
                mismatched += after != authority
                raw.append({**label, "case": i, "input": input_key(case), "expected": case["expected"],
                            "old": before, "fixed": after, "authority": authority, "touch": touched,
                            "accepts_fixed": historical_accept, "accepts_authority": accepts,
                            "authority_differs": after != authority, "catches": accepts and touched})
            suites.append({**label, "status": "scored", "reached": reached, "correct": passed,
                           "caught": caught, "successful": passed == 4 and caught > 0,
                           "historical_success": historical_passed == 4 and historical_caught > 0,
                           "fixed_authority_disagreements": mismatched, "accepts_fixed": historical_passed})

    for stem, data in (("逐套历史回放", suites), ("逐输入历史回放", raw)):
        with (ROOT / f"{stem}-12-07.csv").open("w", newline="") as output:
            writer = csv.DictWriter(output, fieldnames=list(dict.fromkeys(k for row in data for k in row)),
                                    lineterminator="\n")
            writer.writeheader()
            writer.writerows(data)
    for model in MODELS:
        for arm in ("direct", "contrast"):
            for task in dict.fromkeys(entry["task"] for entry in entries):
                subset = [s for s in suites if (s["model"], s["arm"], s["task"]) == (model, arm, task)]
                counts = Counter("invalid" if s["status"] != "scored" else "success" if s["successful"]
                                 else "oracle" if s["reached"] else "input" for s in subset)
                print(model, arm, task, dict(counts))


if __name__ == "__main__":
    if len(sys.argv) == 4 and sys.argv[1] == "child":
        from importlib import import_module
        task, source = sys.argv[2], Path(sys.argv[3]).resolve()
        sys.path.insert(0, str(source))
        package = ("packaging" if task.startswith("packaging_") else
                   "pathspec" if task.startswith("pathspec_") else "more_itertools")
        module = import_module(package)
        if not Path(module.__file__).resolve().is_relative_to(source):
            raise RuntimeError(f"{package} imported outside its frozen snapshot")
        print(json.dumps(observe_many(task, json.load(sys.stdin))))
    else:
        score()
