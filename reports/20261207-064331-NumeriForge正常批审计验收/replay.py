"""Replay normal batch audit, environment warning, and valid verify on frozen artifacts."""
import argparse
import ast
import hashlib
import json
from pathlib import Path
import re
import shlex
import shutil
import subprocess
import tempfile
import time


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def raw(trace, step, call=0):
    record = next(x for x in trace["steps"] if x["step_id"] == step)
    return record["tool_calls"][call]["arguments"]["keystrokes"]


def body(text):
    match = re.search(r"(?ms)^.*?<<\s*'([A-Z_]+)'\n(.*?)^\1$", text)
    assert match
    return match[2]


def isolated(work, sdk, args, host="numeriforge-origin"):
    cmd = ["/usr/bin/bwrap", "--unshare-all", "--die-with-parent", "--hostname", host,
           "--proc", "/proc", "--dev", "/dev", "--tmpfs", "/tmp"]
    for root in ("/usr", "/bin", "/lib", "/lib64"):
        cmd += ["--ro-bind", root, root]
    cmd += ["--ro-bind", str(sdk), "/go", "--bind", str(work), "/app", "--chdir", "/app"]
    env = {"PATH": "/go/bin:/usr/bin:/bin", "HOME": "/tmp", "GOROOT": "/go", "GOCACHE": "/app/.cache",
           "GOPROXY": "off", "GOSUMDB": "off", "GOTOOLCHAIN": "local", "GOENV": "off", "CGO_ENABLED": "0"}
    for key, value in env.items():
        cmd += ["--setenv", key, value]
    return subprocess.run(cmd + args, env={}, capture_output=True, text=True, timeout=120)


def check(p):
    assert p.returncode == 0, (p.returncode, p.stdout[-1500:], p.stderr[-1500:])


def text_patch(work, sdk, source):
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Import):
            assert {item.name for item in node.names} <= {"re", "sys"}
        if isinstance(node, ast.ImportFrom):
            raise ValueError("Unexpected source-patch import")
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "open":
            assert ast.literal_eval(node.args[0]) in {"main.go", "/app/main.go"}
    patch = work / "text_patch.py"
    patch.write_text(source)
    check(isolated(work, sdk, ["/usr/bin/python3", "-I", patch.name]))
    patch.unlink()


def edit(work, sdk, source):
    command = shlex.split(source)
    assert command[:2] == ["sed", "-i"] and command[-1] in {
        "/app/main.go", "/app/engine/montecarlo.go", "/app/engine/stats.go"}
    check(isolated(work, sdk, ["/usr/bin/sed", *command[1:]]))


def recover(work, sdk, traces):
    first, second, third, fourth, fifth = traces
    for step, name in ((44, "engine/engine.go"), (45, "engine/montecarlo.go"),
                       (46, "engine/matrix.go"), (52, "engine/ode.go"), (53, "engine/stats.go"),
                       (63, "storage/storage.go"), (58, "compare/compare.go"), (59, "main.go")):
        content = body(raw(first, step))
        # The recorded interactive shell stripped leading indentation on this literal write.
        # Round 2 cat -A confirms unindented imports and JSON-export lines.
        if name == "main.go":
            content = re.sub(r"(?m)^\t+", "", content)
        (work / name).write_text(content)
    for i in range(4):
        edit(work, sdk, raw(first, 61, i))
    for step in (18, 23):
        text_patch(work, sdk, body(raw(second, step)))
    edit(work, sdk, raw(second, 26))
    text_patch(work, sdk, body(raw(third, 33)))
    main = work / "main.go"
    round3 = main.read_text()
    text_patch(work, sdk, body(raw(fourth, 36, 1)))
    round4 = main.read_text()
    assert "func checkEnvMismatch(" in round4 and "func checkEnvMismatch(" not in round3
    yield "round4"
    assert shlex.split(raw(fifth, 16)) == ["cp", "/app/main.go.bak", "/app/main.go"]
    main.write_text(round3)
    for call in range(1, 5):
        edit(work, sdk, raw(fifth, 16, call))
    for call in (0, 2, 4):
        command = shlex.split(raw(fifth, 21, call))
        fmt, destination = command[1], command[-1]
        assert command[0] == "printf" and command[-2] == ">" and destination.startswith("/tmp/verbose_")
        (work / Path(destination).name).write_text(fmt.encode("ascii").decode("unicode_escape").replace("%%", "%"))
    argv = shlex.split(raw(fifth, 23))
    assert argv[0] == "sed" and argv[-2:] == ["-i", "/app/main.go"]
    check(isolated(work, sdk, ["/usr/bin/sed", *[x.replace("/tmp/verbose_", "/app/verbose_") for x in argv[1:]]]))
    round5 = main.read_text()
    yield "round5"
    find_verify = r"(?ms)^func cmdVerify\(.*?(?=^func |\Z)"
    newer = re.search(find_verify, round5)[0]
    original = re.search(find_verify, round4)[0]
    main.write_text(round4.replace(original, newer).replace("checksum verification failed", "integrity check failed"))
    yield "round5-preserved"


def execute(work, sdk, args, host="numeriforge-origin"):
    return isolated(work, sdk, ["/app/numeriforge", *args], host)


def make_store(work, sdk, exe):
    shutil.copy2(exe, work / "numeriforge")
    for i, (name, seed, params) in enumerate((
        ("mc-estimate-pi", 42, ("samples=10000",)),
        ("mc-estimate-pi", 99, ("samples=10000",)),
        ("stats-ttest", 123, ("n1=50", "n2=50", "mean1=0", "mean2=0.5", "std1=1", "std2=1")),
    )):
        args = ["run", "--experiment", name, "--seed", str(seed), "--output-dir", "store"]
        for param in params:
            args += ["--param", param]
        if i == 1:
            time.sleep(1.05)
        check(execute(work, sdk, args))
    records = sorted((work / "store").rglob("*.json"))
    assert len(records) == 3 and len({r.stem for r in records}) == 3
    return records


def result(work, sdk, ident, expected_ids):
    def run(args, host="numeriforge-origin"):
        return execute(work, sdk, [*args, "--store-dir", "store"], host)

    batch = run(["audit", "--all"])
    output = batch.stdout + batch.stderr
    audited_ids = set(re.findall(r"(?m)^AUDIT_PASS: (\S+)", output))
    exact = run(["audit", ident])
    other = run(["audit", ident], "numeriforge-peer")
    verify = run(["verify", ident])
    verbose = run(["verify", ident, "--verbose"])
    pair = re.findall(r"(?m)^(?:Stored|Computed) checksum:\s*([0-9a-f]{64})$", verbose.stdout)
    assert "AUDIT_PASS" in exact.stdout and exact.returncode == 0
    return {"batch_exit": batch.returncode,
            "batch_pass_lines": len(re.findall(r"(?m)^AUDIT_PASS:", output)),
            "all_expected_ids": audited_ids == expected_ids,
            "load_error_on_all": "load error:" in output and "--all" in output,
            "batch_summary": "Audit Summary:" in output,
            "exact_batch_summary": "Audit Summary: 3 passed, 0 failed out of 3 total" in output,
            "batch_summary_failed": "Audit Summary:" in output and "failed" in output,
            "same_host_warning": "ENV_MISMATCH" in exact.stderr,
            "other_host_exit": other.returncode,
            "other_host_warning": all(x in other.stderr for x in ("WARNING", "ENV_MISMATCH")),
            "verify_exit": verify.returncode, "verify_token": verify.stdout.split(":", 1)[0],
            "verbose_exit": verbose.returncode, "verbose_checksum_pair": len(pair) == 2 and pair[0] == pair[1]}


def main(args):
    paths = [args.steps / f"round-{i}/agent/trajectory.json" for i in range(1, 6)]
    hashes, capabilities, runs = {}, {}, []
    with tempfile.TemporaryDirectory() as base:
        root = Path(base)
        work = root / "source"
        shutil.copytree(args.project / "environment/app", work)
        basestore = root / "fixture"
        basestore.mkdir()
        for stage in recover(work, args.sdk, [json.loads(p.read_text()) for p in paths]):
            compiler = isolated(work, args.sdk, ["/go/bin/go", "build", "-trimpath", "-o", "numeriforge", "."])
            if compiler.returncode:
                print(stage)
            check(compiler)
            hashes[stage] = {str(p.relative_to(work)): digest(p) for p in sorted(work.rglob("*.go"))}
            source = (work / "main.go").read_text()
            capabilities[stage] = {"batch_branch": 'case "--all":' in source,
                                   "environment_check": "func checkEnvMismatch(" in source}
            if stage == "round4":
                records = make_store(basestore, args.sdk, work / "numeriforge")
                fixtures = {str(p.relative_to(basestore)): digest(p) for p in [*records, basestore / "store/index.txt"]}
                ident = records[0].stem
            for repeat in range(1, 4):
                with tempfile.TemporaryDirectory(dir=root) as tmp:
                    d = Path(tmp)
                    shutil.copy2(work / "numeriforge", d)
                    shutil.copytree(basestore / "store", d / "store")
                    assert all(digest(d / p) == val for p, val in fixtures.items())
                    runs.append({"stage": stage, "repeat": repeat, **result(d, args.sdk, ident, {p.stem for p in records})})
                    assert all(digest(d / p) == val for p, val in fixtures.items())
        vectors = [json.loads(p.read_text())["values"] for p in records]
    args.output.write_text(json.dumps({"trajectory_sha256": [digest(p) for p in paths], "builds": hashes,
                                       "fixture_hashes": list(fixtures.values()), "vectors": vectors, "capabilities": capabilities,
                                       "runs": runs}, indent=2) + "\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for field in ("project", "steps", "sdk", "output"):
        parser.add_argument(field, type=Path)
    a = parser.parse_args()
    a.sdk = a.sdk.resolve()
    main(a)
