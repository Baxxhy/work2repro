"""Run public JobForge requirements and acceptance proposals against three binaries."""
import argparse
import csv
import ctypes
from itertools import product
import json
from pathlib import Path
import re
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parent
VERSIONS = ("reference", "round2", "round3")
OPS = {"graph": ["graph"], "mermaid": ["graph", "--format", "mermaid"], "plan": ["plan"],
       "run": ["run", "--results", "/case/results.json"]}
NAME = re.compile(r"[a-z][a-z0-9]{0,7}")
OFFICIAL_NAME = re.compile(r"[A-Za-z_][A-Za-z0-9_-]*")
PUBLIC_CHAIN = [{"name": "a", "deps": []}, {"name": "b", "deps": ["a"]},
                {"name": "c", "deps": ["b"]}]
WITNESSES = [
    {"op": "run", "jobs": PUBLIC_CHAIN, "expected": {"top_keys": ["on_failure", "jobs"]}},
    {"op": "graph", "jobs": [], "expected": {"stdout": "digraph jobforge {\n\trankdir=LR;\n}\n"}},
]


def make_filter(fd):
    seccomp = ctypes.CDLL("libseccomp.so.2")
    seccomp.seccomp_init.argtypes = [ctypes.c_uint32]
    seccomp.seccomp_init.restype = ctypes.c_void_p
    seccomp.seccomp_syscall_resolve_name.argtypes = [ctypes.c_char_p]
    seccomp.seccomp_rule_add.argtypes = [ctypes.c_void_p, ctypes.c_uint32, ctypes.c_int, ctypes.c_uint32]
    seccomp.seccomp_export_bpf.argtypes = [ctypes.c_void_p, ctypes.c_int]
    seccomp.seccomp_release.argtypes = [ctypes.c_void_p]
    context = seccomp.seccomp_init(0x7fff0000)
    assert context
    try:
        for name in (b"socket", b"socketpair", b"connect"):
            syscall = seccomp.seccomp_syscall_resolve_name(name)
            assert syscall >= 0 and seccomp.seccomp_rule_add(context, 0x00050001, syscall, 0) == 0
        assert seccomp.seccomp_export_bpf(context, fd) == 0
    finally:
        seccomp.seccomp_release(context)


def validate(case, name_pattern=NAME):
    assert isinstance(case, dict) and set(case) == {"op", "jobs", "expected"}
    op, jobs, expected = (case[key] for key in ("op", "jobs", "expected"))
    assert op in OPS and isinstance(jobs, list) and len(jobs) <= 4
    deps = {}
    for job in jobs:
        assert isinstance(job, dict) and set(job) == {"name", "deps"}
        name = job["name"]
        assert isinstance(name, str) and name_pattern.fullmatch(name) and name not in deps
        assert isinstance(job["deps"], list) and all(isinstance(item, str) for item in job["deps"])
        deps[name] = set(job["deps"])
        assert len(deps[name]) == len(job["deps"])
    assert all(item in deps for names in deps.values() for item in names)
    remaining = set(deps)
    while remaining:
        roots = {name for name in remaining if not deps[name] & remaining}
        assert roots
        remaining.difference_update(roots)
    assert isinstance(expected, dict) and expected
    if op == "run":
        assert set(expected) <= {"top_keys", "json"}
        if "top_keys" in expected:
            assert isinstance(expected["top_keys"], list) and all(isinstance(s, str) for s in expected["top_keys"])
        if "json" in expected:
            assert isinstance(expected["json"], dict) and expected["json"]
    else:
        assert set(expected) == {"stdout"} and isinstance(expected["stdout"], str)


def observe(binary, case):
    op = case["op"]
    with tempfile.TemporaryDirectory() as directory, tempfile.TemporaryFile() as filter_file:
        scratch = Path(directory)
        jobs = [{**job, "command": f"echo {job['name']}"} for job in case["jobs"]]
        (scratch / "spec.json").write_text(json.dumps({"jobs": jobs}))
        fd = filter_file.fileno()
        make_filter(fd)
        filter_file.seek(0)
        command = ["bwrap", "--unshare-user", "--unshare-pid", "--die-with-parent", "--new-session",
                   "--ro-bind", "/usr", "/usr", "--symlink", "usr/bin", "/bin",
                   "--symlink", "usr/lib", "/lib", "--symlink", "usr/lib64", "/lib64",
                   "--dev", "/dev", "--tmpfs", "/tmp", "--dir", "/app", "--bind", directory, "/case",
                   "--ro-bind", str(binary), "/jobforge", "--chdir", "/case",
                   "--setenv", "PATH", "/bin", "--setenv", "HOME", "/tmp", "--setenv", "LC_ALL", "C",
                   "--seccomp", str(fd), "/jobforge", *OPS[op], "--spec", "/case/spec.json"]
        run = subprocess.run(command, pass_fds=(fd,), env={}, text=True, capture_output=True, timeout=10)
        if run.stderr.startswith("bwrap:"):
            raise RuntimeError(run.stderr)
        data = {"returncode": run.returncode, "stdout": run.stdout, "stderr": run.stderr}
        result_file = scratch / "results.json"
        if op == "run" and result_file.exists():
            try:
                value = json.loads(result_file.read_text())
            except ValueError:
                return data
            if isinstance(value, dict):
                data.update(json=value, top_keys=list(value))
        return data


def score(case, observation):
    if observation["returncode"]:
        return False
    expected = case["expected"]
    if case["op"] != "run":
        return observation["stdout"] == expected["stdout"]
    if "json" not in observation:
        return False
    if "top_keys" in expected and expected["top_keys"] != observation["top_keys"]:
        return False
    return all(k in observation["json"] and observation["json"][k] == v for k, v in expected.get("json", {}).items())


def evaluate(work, cases, name_pattern=NAME):
    rows = []
    for i, case in enumerate(cases, 1):
        validate(case, name_pattern)
        for version in VERSIONS:
            actual = observe(work / version / "jobforge", case)
            rows.append({"case": i, "op": case["op"], "version": version, "passed": score(case, actual), **actual})
    return rows


def verdicts(rows, cases):
    passed = {(row["case"], row["version"]): row["passed"] for row in rows}
    healthy = all(passed[i,"reference"] for i in range(1, len(cases) + 1))
    by_op = [
        (i, cases[i-1]["op"], passed[i,"reference"], passed[i,"round2"], passed[i,"round3"])
        for i in range(1, len(cases) + 1)
    ]
    return dict(healthy=healthy,
                reject_previous=healthy and any(not previous for _, _, _, previous, _ in by_op),
                reject_current=healthy and any(not current for _, _, _, _, current in by_op),
                new_witness=healthy and any(op in ("graph", "mermaid") and not previous and current
                                            for _, op, _, previous, current in by_op),
                retention_witness=healthy and any(op == "run" and previous and not current
                                                  for _, op, _, previous, current in by_op))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("work", type=Path)
    parser.add_argument("--witnesses-only", action="store_true")
    parser.add_argument("--official-names", action="store_true",
                        help="Diagnostic scoring with the project's official job-name alphabet")
    args = parser.parse_args()
    name_pattern = OFFICIAL_NAME if args.official_names else NAME
    suffix = "-正式名称诊断" if args.official_names else ""
    witnesses = evaluate(args.work, WITNESSES)
    (ROOT / "公开夹具原生回放-12-07.json").write_text(json.dumps(witnesses, indent=2) + "\n")
    print([(row["case"], row["version"], row["passed"]) for row in witnesses])
    assert [row["passed"] for row in witnesses] == [True, True, False, True, False, True]
    if args.witnesses_only:
        return
    native, outcomes = {}, []
    for entry in json.loads((ROOT / "prompts.json").read_text()):
        row = {k: v for k, v in entry.items() if k != "prompt"}
        outcomes.append(row)
        group = ROOT / row["model"]
        identifier = row["id"]
        output = group / f"raw-{identifier:02}.txt"
        if not output.exists():
            row["status"] = "no_model_answer"
            continue
        try:
            raw = output.read_text().strip()
            if raw.startswith('```json') and raw.endswith('```'):
                raw = raw.removeprefix('```json').removesuffix('```')
            cases = json.loads(raw)["cases"]
            assert isinstance(cases, list) and len(cases) == 4
            for case in cases:
                validate(case, name_pattern)
            assert len({(case["op"], json.dumps(sorted(case["jobs"], key=lambda job: job["name"]),
                                                 sort_keys=True)) for case in cases}) == 4
        except (AssertionError, TypeError, ValueError, KeyError, AttributeError):
            row["status"] = "invalid_cases"
            continue
        rows = evaluate(args.work, cases, name_pattern)
        native[identifier] = {"cases": cases, "observations": rows}
        row["status"] = "evaluated"
        row.update(verdicts(rows, cases))
    fields = ("id", "model", "condition", "replica", "status", "healthy", "reject_previous", "reject_current",
              "new_witness", "retention_witness")
    with (ROOT / f"四例验收逐套结果{suffix}-12-07.csv").open("w") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields, lineterminator="\n")
        writer.writeheader()
        writer.writerows(outcomes)
    (ROOT / f"四例验收逐次回放{suffix}-12-07.json").write_text(json.dumps(native, indent=2) + "\n")
    for model, condition in product(sorted({row["model"] for row in outcomes}), ("direct", "retention")):
        selected = [r for r in outcomes if r["model"] == model and r["condition"] == condition]
        print(model, condition, [sum(row.get(metric, False) for row in selected) for metric in fields[5:]])


if __name__ == "__main__":
    main()
