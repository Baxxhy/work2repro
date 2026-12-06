"""Restore and replay the ordinary build fixtures in network-free temporary workspaces."""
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
import textwrap

ROOT = Path(__file__).resolve().parent
CONDITIONS = ("old", "new", "flag", "queue", "both")
OMIT = {"duration_ms", "cache_key"}


def sha(data):
    return hashlib.sha256(data).hexdigest()


def scoped(work, sdk, deps, argv):
    cmd = ["/usr/bin/bwrap", "--unshare-all", "--die-with-parent",
           "--ro-bind", "/usr", "/usr", "--ro-bind", "/bin", "/bin", "--ro-bind", "/lib", "/lib",
           "--ro-bind", "/lib64", "/lib64", "--proc", "/proc", "--dev", "/dev", "--tmpfs", "/tmp",
           "--ro-bind", str(sdk), "/go", "--ro-bind", str(deps), "/gomod",
           "--bind", str(work), "/app", "--chdir", "/app"]
    for k, v in {"PATH": "/go/bin:/usr/bin:/bin", "HOME": "/tmp", "GOROOT": "/go",
                 "GOPROXY": "off", "GOSUMDB": "off", "GOTOOLCHAIN": "local",
                 "CGO_ENABLED": "0", "GOENV": "off", "GOCACHE": "/app/.cache",
                 "GOMODCACHE": "/gomod", "LANG": "C"}.items():
        cmd.extend(("--setenv", k, v))
    return subprocess.run(cmd + argv, text=True, capture_output=True, timeout=40, env={})


def command(trace, step, ordinal):
    s = next(x for x in trace["steps"] if x["step_id"] == step)
    return s["tool_calls"][ordinal]["arguments"]["keystrokes"]


def heredoc(text, marker):
    return re.search(rf"(?ms)^[^\n]+<<[ ]*'{marker}'\n(.*?)^{marker}$", text)[1]


def recover(trace_dir):
    traces = [(trace_dir / f"round-{i}/agent/trajectory.json").read_bytes() for i in (1, 2)]
    r1, r2 = map(json.loads, traces)
    code = ast.parse(heredoc(command(r1, 5, 0), "PYEOF"))
    literal = next(n.value for n in code.body if isinstance(n, ast.Assign) and n.targets[0].id == "code")
    assert isinstance(literal, ast.Call) and literal.func.attr == "dedent"
    old = textwrap.dedent(ast.literal_eval(literal.args[0]))
    new = "".join(heredoc(command(r2, step, call), "GOEOF") for step, call in [(24, 2), (25, 0)])
    return old, new, [sha(t) for t in traces]


def replace_once(source, a, b):
    assert source.count(a) == 1, a
    return source.replace(a, b)


def flag_only(source):
    anchor = '\tfs := flag.NewFlagSet("build", flag.ContinueOnError)\n'
    source = replace_once(source, anchor, anchor + '\ttargetsFlag := fs.String("targets", "", "comma-separated target names")\n')
    block = """\ttargets := fs.Args()
\tfor _, part := range strings.Split(*targetsFlag, ",") {
\t\tif name := strings.TrimSpace(part); name != "" {
\t\t\ttargets = append(targets, name)
\t\t}
\t}
"""
    return replace_once(source, "\ttargets := fs.Args()\n", block)


def queue_only(source):
    a = "\t\t\t\tif depsDone && reports[name] == nil {\n\t\t\t\t\tready <- name"
    b = "\t\t\t\tif depsDone && reports[name] == nil && !inReady[name] {\n\t\t\t\t\tinReady[name] = true\n\t\t\t\t\tready <- name"
    return replace_once(source, a, b)


def fixtures(test):
    blocks = re.split(r"(?m)^# Test (\d+): [^\n]*$", test.read_text())
    by_number = dict(zip(blocks[1::2], blocks[2::2], strict=True))
    out = {}
    for n, case in [("14", "selection"), ("16", "diamond"), ("19", "imports")]:
        body = by_number[n]
        entries = re.findall(r'(?ms)^cat > "\$T[0-9]+/([^"]+)" << \'TOMLEOF\'\n(.*?)^TOMLEOF$', body)
        out[case] = dict(entries)
        assert "pipeline.toml" in out[case]
    return out


def launch(work, sdk, deps, args):
    p = scoped(work, sdk, deps, ["./buildctl", "build", "--config", "pipeline.toml", *args])
    out = json.loads(p.stdout) if p.stdout.strip().startswith("{") else {}
    report = dict(summary={k: v for k, v in out.get("summary", {}).items() if k not in OMIT},
                  targets=[(x["name"], x["status"]) for x in out.get("targets", [])])
    return dict(exit=p.returncode, unknown_targets_flag="flag provided but not defined: -targets" in p.stderr,
                stderr=p.stderr, report=report)


def evaluate(build, name, repeat, dirs, inputs, sdk, deps):
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        shutil.copy2(dirs / build / "buildctl", work / "buildctl")
        for filename, contents in inputs[name].items():
            p = work / filename
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(contents)
        args = {"selection": ["--targets", "feature-a"], "diamond": ["--parallel", "1"],
                "imports": []}[name]
        result = launch(work, sdk, deps, args)
        files = {}
        for file in ("base.txt", "a.txt", "b.txt", "log.txt", "setup.txt", "app.txt"):
            p = work / file
            files[file] = p.read_text().splitlines() if p.is_file() else None
        ok = result["exit"] == 0
        summary = result["report"]["summary"]
        if name == "selection":
            physical = files["base.txt"] == ["base"] and files["a.txt"] == ["feature-a"] and files["b.txt"] is None
            passed = ok and physical and summary.get("total") == 2
        elif name == "diamond":
            log = files["log.txt"] or []
            physical = sorted(log) == ["base", "left", "right", "top"] and log[0] == "base" and log[-1] == "top"
            passed = ok and physical and summary.get("built") == 4
        else:
            physical = files["setup.txt"] == ["setup-done"] and files["app.txt"] == ["setup-done", "app-done"]
            passed = ok and physical and summary.get("built") == 2 and not (work / "libs/setup.txt").exists()
        return dict(build=build, case=name, repeat=repeat, passed=passed, physical=physical, files=files, **result)


def main():
    arg = argparse.ArgumentParser(description=__doc__)
    for x in ("project", "trace", "sdk", "module", "sums", "output"):
        arg.add_argument(x, type=Path)
    a = arg.parse_args()
    project, sdk, deps = (a.project.resolve(), a.sdk.resolve(), a.module.resolve())
    old, new, traces = recover(a.trace.resolve())
    seeds = fixtures(project / "steps/round-2/tests/test.sh")
    builds = dict(zip(CONDITIONS, (old, new, flag_only(new), queue_only(new), flag_only(queue_only(new))), strict=True))
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        for name, code in builds.items():
            folder = root / name
            folder.mkdir()
            (folder / "main.go").write_text(code)
            shutil.copyfile(project / "environment/app/go.mod", folder / "go.mod")
            shutil.copyfile(a.sums, folder / "go.sum")
            p = scoped(root, sdk, deps, ["/bin/sh", "-c",
                       "cd " + shlex.quote(name) + " && /go/bin/go build -o buildctl ."])
            assert p.returncode == 0, (name, p.stderr)
        rows = [evaluate(c, case, i, root, seeds, sdk, deps) for c in CONDITIONS
                for case in seeds for i in range(1, 13)]
    evidence = dict(source_sha256={k: sha(v.encode()) for k, v in builds.items()},
                    trace_sha256=traces, fixtures=seeds, rows=rows)
    a.output.write_text(json.dumps(evidence, indent=2) + "\n")


if __name__ == "__main__":
    main()
