"""Run generated, data-only tests against fixed public formatter versions."""
from argparse import ArgumentParser
from concurrent.futures import ThreadPoolExecutor
from functools import partial
import ast
import csv
import json
import os
from pathlib import Path
from runpy import run_path
import re
import subprocess
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parent
MODELS = ("gpt-6-luna", "gpt-6.2-sol")
VERSIONS = {"black": ("24.3.0", "24.2.0", "23.10.1", "23.11.0"),
            "prettier": ("1.16.0", "1.15.3", "1.3.1", "1.4.0"),
            "nushell": ("0.108.0", "0.107.0", "0.106.0", "0.107.0")}
DECL = re.compile(r"(?m)^\s*(?:const|let|var)\s+([\w$]+)\s*=\s*\{([^\n]*)")


def assigned_value(node):
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.UAdd, ast.USub)):
        node = node.operand
    return isinstance(node, ast.Constant) and type(node.value) is int


def validate(task, case):
    assert set(case) == {"input", "expect"}, "case keys"
    inp, exp = case["input"], case["expect"]
    assert exp.keys() <= {"success", "equals", "contains", "excludes"}, "unsupported assertion key"
    assert type(exp["success"]) is bool, "success must be boolean"
    if "equals" in exp:
        assert isinstance(exp["equals"], str) and len(exp["equals"]) <= 4000, "invalid equals"
    for prop in ("contains", "excludes"):
        if prop in exp:
            val = exp[prop]
            assert isinstance(val, list) and val and all(isinstance(x, str) and 0 < len(x) <= 4000 for x in val), prop
    if task == "nushell":
        assert set(inp) == {"value", "mode"} and type(inp["value"]) is int, "integer and mode required"
        assert -(2**63) <= inp["value"] < 2**63, "signed integer out of range"
        assert inp["mode"] is None or re.fullmatch(r"[A-Za-z]{1,30}", inp["mode"]), "invalid mode representation"
        return
    assert set(inp) == {"source", "range"}, "file and range required"
    source, span = inp["source"], inp["range"]
    assert isinstance(source, str) and source.isascii() and 0 < len(source) <= 1600 and "\x00" not in source, "fixture"
    if span is not None:
        assert isinstance(span, list) and len(span) == 2 and all(type(n) is int for n in span), "range pair"
        low = 1 if task == "black" else 0
        high = len(source.splitlines()) + 1 if task == "black" else len(source)
        assert low <= span[0] <= span[1] <= high, "range bounds"
    if task == "black":
        tree = ast.parse(source)
        assert tree.body, "empty Python fixture"
        for node in tree.body:
            assert isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name), "assignment fixture"
            val = node.value
            assert assigned_value(val) or isinstance(val, ast.List) and all(assigned_value(v) for v in val.elts), "integer or list fixture"


def assert_case(result, expect):
    success, output = result
    return (success == expect["success"] and expect.get("equals", output) == output
            and all(s in output for s in expect.get("contains", []))
            and all(s not in output for s in expect.get("excludes", [])))


def execute(task, version, inp, formats, nushell, work):
    if task == "nushell":
        binary = nushell / f"nu-{version}-x86_64-unknown-linux-musl/nu"
        flag = "" if inp["mode"] is None else " --endian " + inp["mode"]
        cmd = [binary, "--no-config-file", "--error-style", "plain", "-c",
               f'{inp["value"]} | format bits{flag}']
        result = subprocess.run(cmd, cwd=work, capture_output=True, text=True, timeout=15)
        return result.returncode == 0, result.stdout.strip()
    is_black = task == "black"
    target = work / ("fixture.py" if is_black else "fixture.js")
    target.write_text(inp["source"], encoding="ascii")
    if is_black:
        cmd = [formats / "venv/bin/python", "-m", "black", "--quiet"]
        env = {**os.environ, "PYTHONPATH": str(formats / f"black-{version}"),
               "BLACK_CACHE_DIR": str(work / "cache")}
    else:
        cmd = [formats / f"npm-{version}/node_modules/.bin/prettier", "--parser", "babylon"]
        env = None
    if inp["range"] is not None:
        a, b = inp["range"]
        cmd += ["--line-ranges", f"{a}-{b}"] if is_black else ["--range-start", str(a), "--range-end", str(b)]
    result = subprocess.run([*cmd, target.name], cwd=work, env=env, capture_output=True, text=True, timeout=15)
    if is_black:
        output = target.read_text()
        if result.returncode == 0:
            assert ast.dump(ast.parse(output)) == ast.dump(ast.parse(inp["source"])), "unexpected format semantics"
    else:
        output = result.stdout
    return result.returncode == 0, output


def declarations(text):
    return {m[1]: bool(re.search(r"}\s*;?\s*$", m[2])) for m in DECL.finditer(text)}


def recent_witness(task, inp, correct, historical):
    if correct == historical or not correct[0]:
        return False
    if task == "nushell":
        return inp["mode"] in ("big", "little", "native")
    if inp["range"] is None or not historical[0]:
        return False
    if task == "black":
        lines = inp["source"].splitlines()
        start, end = inp["range"]
        tail = max(i for i, s in enumerate(lines, 1) if s.strip())
        if not start <= tail < end:
            return False
        assignments = [ast.parse(text).body for text in (inp["source"], correct[1], historical[1])]
        if len({len(nodes) for nodes in assignments}) != 1:
            return False
        selected_changed, unselected_difference = False, False
        for original, ref, old in zip(*assignments, strict=True):
            orig_text, ref_text, old_text = [ast.get_source_segment(text, node)
                                            for text, node in zip((inp["source"], correct[1], historical[1]),
                                                                  (original, ref, old), strict=True)]
            if start <= original.lineno <= end:
                selected_changed |= orig_text != ref_text
            else:
                unselected_difference |= orig_text == ref_text and old_text != ref_text
        return selected_changed and unselected_difference
    before, after = declarations(historical[1]), declarations(correct[1])
    return any(before[name] and not after[name] for name in before.keys() & after.keys())


def evaluate_case(task, case, formats, nushell, work):
    inp, exp = case["input"], case["expect"]
    v_current, v_recent, v_prior, _ = VERSIONS[task]
    correct, historical = [execute(task, v, inp, formats, nushell, work) for v in (v_current, v_recent)]
    if task == "nushell":
        prior = execute(task, v_prior, inp, formats, nushell, work) if inp["mode"] is None else correct
        scope = prior
    else:
        prior = execute(task, v_prior, inp, formats, nushell, work)
        full_input = {**inp, "range": None}
        scope = execute(task, v_current, full_input, formats, nushell, work) if inp["range"] is not None else correct
    green = assert_case(correct, exp)
    selection = recent_witness(task, inp, correct, historical)
    accepted_scope = green and not assert_case(scope, exp)
    missed = ((not assert_case(historical, exp)) if selection else False)
    return {"input": inp, "expect": exp, "current": correct, "recent": historical, "prior": prior, "scope": scope,
            "correct": green, "witness_recent": selection, "reject_recent": green and missed,
            "reject_prior": green and not assert_case(prior, exp), "reject_scope": accepted_scope}


def load_cases(entry, loc):
    label = f"{entry['id']:02}"
    status_path = loc / f"status-{label}.json"
    if not status_path.exists():
        return "pending", None
    status = json.loads(status_path.read_text())
    if not status.get("captured") or status.get("used_tools"):
        return "uncaptured", None
    raw = (loc / f"raw-{label}.txt").read_text().strip()
    wrapper = re.fullmatch(r"```(?:json)?\s*(.*?)\s*```", raw, re.S | re.I)
    document = json.loads(wrapper[1] if wrapper else raw)
    cases = document["cases"]
    assert type(cases) is list and len(cases) == 4, "four cases required"
    unique = {json.dumps(case["input"], sort_keys=True) for case in cases}
    assert len(unique) == len(cases), "duplicate cases"
    assert any(case["expect"].keys() - {"success"} for case in cases), "an output assertion is required"
    for case in cases:
        validate(entry["task"], case)
    return "scored", cases


def legacy_check(formats, nushell, work):
    legacy = run_path(str(ROOT / "校准后补跑" / "prepare.py"))["LEGACY"]
    for task, cases in legacy.items():
        for case in cases:
            validate(task, case)
            actual = execute(task, VERSIONS[task][-1], case["input"], formats, nushell, work)
            assert assert_case(actual, case["expect"]), (task, case, actual)


def evaluate_run(item, formats, nushell):
    model, e, loc, variant = item
    results = []
    entry = {"model": model, **{k: e[k] for k in ("id", "task", "arm", "replica")}, "variant": variant}
    try:
        status, cases = load_cases(e, loc)
    except (ValueError, KeyError, AttributeError, AssertionError, TypeError, SyntaxError) as err:
        status, cases = "invalid", None
        entry["reason"] = str(err)
    if cases:
        with TemporaryDirectory() as scratch:
            work = Path(scratch)
            for case in cases:
                results.append(evaluate_case(e["task"], case, formats, nushell, work))
        entry.update(green=all(row["correct"] for row in results),
                     **{k: any(row[k] for row in results) for k in
                        ("witness_recent", "reject_recent", "reject_prior", "reject_scope")},
                     same_case_recent_scope=any(row["reject_recent"] and row["reject_scope"] for row in results))
    entry["status"] = status
    print(model, e["id"], variant, status, flush=True)
    return entry, {**entry, "cases": results}


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("formats", type=Path)
    parser.add_argument("nushell", type=Path)
    parser.add_argument("--legacy-only", action="store_true")
    parser.add_argument("--workers", type=int, default=8)
    args = parser.parse_args()
    recovery = ROOT / "校准后补跑"
    entries = json.loads((ROOT / "prompts.json").read_text())
    corrected = {e["id"]: e for e in json.loads((recovery / "prompts.json").read_text())}
    assert set(corrected) == {9, 10}
    with TemporaryDirectory() as root:
        legacy_check(args.formats, args.nushell, Path(root))
    if args.legacy_only:
        print("All six smoke assertions verified on the early versions.")
        return
    tasks = []
    for model in MODELS:
        for entry in entries:
            if entry["id"] in corrected:
                tasks.append((model, entry, ROOT / model, "initial_uncalibrated"))
                tasks.append((model, corrected[entry["id"]], recovery / model, "primary"))
            else:
                tasks.append((model, entry, ROOT / model, "primary"))
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        pairs = list(pool.map(partial(evaluate_run, formats=args.formats, nushell=args.nushell), tasks))
    summary, all_results = zip(*pairs, strict=True)
    (ROOT / "开放测试逐次执行-12-07.json").write_text(json.dumps(all_results, indent=2) + "\n")
    with (ROOT / "开放测试逐套结果-12-07.csv").open("w", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=list(dict.fromkeys(k for row in summary for k in row)),
                                lineterminator="\n")
        writer.writeheader()
        writer.writerows(summary)


if __name__ == "__main__":
    main()
