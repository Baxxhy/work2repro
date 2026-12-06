"""Rebuild dpipe snapshots from selected trace writes in an offline filesystem sandbox."""
import argparse
import ast
import hashlib
import json
from pathlib import Path
import re
import shutil
import subprocess

PATCHES = ((28, 0), (32, 0), (33, 0), (36, 2), (41, 0), (43, 0), (45, 1),
           (46, 0), (49, 1), (50, 0))
TRANSFORM = re.compile(r"(?ms)^(?:python3 -|cat > /tmp/[a-z0-9_]+\.py) <<'PY'\n(.*?)^PY$")
APPEND = re.compile(r"(?ms)^cat >> main\.go <<'EOF'\n(.*?)^EOF$")


def run(work, compiler, argv):
    cmd = ["/usr/bin/bwrap", "--unshare-all", "--die-with-parent",
           "--ro-bind", "/usr", "/usr", "--ro-bind", "/bin", "/bin", "--ro-bind", "/lib", "/lib",
           "--ro-bind", "/lib64", "/lib64", "--proc", "/proc", "--dev", "/dev", "--tmpfs", "/tmp",
           "--ro-bind", str(compiler), "/go", "--bind", str(work), "/app", "--chdir", "/app"]
    for k, v in {"PATH": "/go/bin:/usr/bin:/bin", "HOME": "/tmp", "GOROOT": "/go",
                 "GOPROXY": "off", "GOSUMDB": "off", "GOTOOLCHAIN": "local",
                 "CGO_ENABLED": "0", "GOENV": "off", "GOCACHE": "/app/.cache"}.items():
        cmd.extend(("--setenv", k, v))
    return subprocess.run(cmd + argv, text=True, capture_output=True, timeout=120, env={})


def check(result):
    if result.returncode:
        raise RuntimeError((result.returncode, result.stdout, result.stderr))
    return result


def command(trace, step, ordinal):
    item = next(row for row in trace["steps"] if row["step_id"] == step)
    return item["tool_calls"][ordinal]["arguments"]["keystrokes"]


def patch(work, compiler, text):
    code = TRANSFORM.search(text)[1]
    tree = ast.parse(code)
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            assert all(alias.name in {"sys", "re"} for alias in node.names)
        if isinstance(node, ast.ImportFrom):
            assert node.module == "pathlib" and [n.name for n in node.names] == ["Path"]
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "Path":
            assert len(node.args) == 1 and isinstance(node.args[0], ast.Constant) and node.args[0].value == "main.go"
    scratch = work / "apply_text_transform.py"
    scratch.write_text(code)
    result = run(work, compiler, ["/usr/bin/python3", "-I", "apply_text_transform.py"])
    scratch.unlink()
    return result


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def restore(trace_dir, compiler, root):
    traces = {}
    hashes = {}
    for r in (1, 2, 3):
        file = trace_dir / f"round-{r}/agent/trajectory.json"
        traces[r] = json.loads(file.read_text())
        hashes[r] = sha(file)
    work = root / "round2"
    work.mkdir(parents=True)
    raw = command(traces[1], 4, 0)
    for filename in ("go.mod", "main.go"):
        body = re.search(rf"(?ms)^cat > {re.escape(filename)} <<'EOF'\n(.*?)^EOF$", raw)[1]
        (work / filename).write_text(body)
    check(run(work, compiler, ["/go/bin/gofmt", "-w", "main.go"]))
    check(run(work, compiler, ["/go/bin/go", "build", "-o", "dpipe", "./..."]))
    r1_binary = sha(work / "dpipe")
    r1_source = sha(work / "main.go")
    r2_builds = []
    for s in (24, 25):
        check(patch(work, compiler, command(traces[2], s, 0)))
        body = APPEND.search(command(traces[2], s, 1))[1]
        with (work / "main.go").open("a") as f:
            f.write(body)
        build = run(work, compiler, ["/go/bin/go", "build", "-o", "dpipe", "main.go"])
        r2_builds.append(dict(step=s, status=build.returncode, stderr=build.stderr))
        assert build.returncode != 0 and sha(work / "dpipe") == r1_binary
    before = {name: sha(work / name) for name in ("main.go", "go.mod")}
    later = root / "round3"
    shutil.copytree(work, later)
    format_log = []
    for step, ordinal in PATCHES:
        change = patch(later, compiler, command(traces[3], step, ordinal))
        if step == 32:
            assert change.returncode != 0 and change.stderr.strip() == "replace applyOp failed"
        else:
            check(change)
        result = run(later, compiler, ["/go/bin/gofmt", "-w", "main.go"])
        format_log.append(dict(step=step, status=result.returncode, stderr=result.stderr))
    check(run(later, compiler, ["/go/bin/go", "build", "-o", "dpipe", "."]))
    record = dict(trajectory=hashes, round1_source=r1_source, round2=before,
                  round2_failed_builds=r2_builds, round2_binary_retained=True,
                  round3={name: sha(later / name) for name in before}, format_at_edits=format_log)
    (root / "recovered-hashes.json").write_text(json.dumps(record, indent=2) + "\n")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("trace", type=Path)
    p.add_argument("go_root", type=Path)
    p.add_argument("output", type=Path)
    args = p.parse_args()
    restore(args.trace.resolve(), args.go_root.resolve(), args.output.resolve())
