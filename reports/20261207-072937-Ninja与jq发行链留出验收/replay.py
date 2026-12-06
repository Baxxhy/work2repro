"""Run predeclared ordinary behavior tests against official release binaries."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import subprocess
import tempfile


ROOT = Path(__file__).resolve().parent
NINJA = ("v1.12.1", "v1.13.0", "v1.13.1", "v1.13.2")
JQ = ("jq-1.7.1", "jq-1.8.0", "jq-1.8.1")
SAMPLE = '{"catalog":[1,2]}'
NINJA_PLAN = "rule gen\n  command = cp $in $out\nbuild a.out: gen a.in\nbuild b.out: gen b.in\n"


def execute(binary, workspace, argv, text=None):
    tool = f"/{binary.name}"
    plan = ["/usr/bin/bwrap", "--unshare-all", "--die-with-parent",
            "--ro-bind", "/usr", "/usr", "--ro-bind", "/bin", "/bin", "--ro-bind", "/lib", "/lib",
            "--ro-bind", "/lib64", "/lib64", "--proc", "/proc", "--dev", "/dev", "--tmpfs", "/tmp",
            "--ro-bind", str(binary), tool, "--bind", str(workspace), "/case", "--chdir", "/case"]
    environment = {"PATH": "/usr/bin:/bin", "HOME": "/tmp", "LC_ALL": "C"}
    proc = subprocess.run(plan + argv, env=environment, text=True, capture_output=True, input=text, timeout=12)
    if proc.stderr.startswith("bwrap:"):
        raise RuntimeError(proc.stderr)
    return proc


def ninja_fixture(binary, case, work):
    if case in {"complete", "interrupt_int", "interrupt_term", "dry_run"}:
        driver = work / "ninja_driver.py"
        driver.write_bytes((ROOT / "ninja_driver.py").read_bytes())
        proc = execute(binary, work, ["/usr/bin/python3", "/case/ninja_driver.py", case])
        assert proc.returncode == 0, proc.stderr
        value = json.loads(proc.stdout)
        assert not value["timed_out"], value
        return value
    assert case == "compdb_targets"
    (work / "build.ninja").write_text(NINJA_PLAN)
    proc = execute(binary, work, ["/ninja", "-t", "compdb-targets", "a.out"])
    files = sorted(row.get("output", row["file"]) for row in json.loads(proc.stdout)) if proc.returncode == 0 else None
    return {"exit": proc.returncode, "selected": files, "tool_unavailable": "unknown tool" in proc.stderr}


def jq_fixture(binary, case, work):
    args, input_text = {
        "compact": (["-c", "."], SAMPLE),
        "indent_zero": (["--indent", "0", "."], SAMPLE),
        "trim": (["-c", "map(trim)"], json.dumps([" a ", "\tb\n", "", "  ", " c d "])),
        "reduce": (["-n", "-c", "reduce range(5) as $x (0; . + $x | select($x != 2))"], ""),
        "stream_newline": (["-c", "-s", "--stream", "."], "[7,8]\n"),
        "stream_eof": (["-c", "-s", "--stream", "."], "[7,8]"),
        "stream_empty": (["-c", "-s", "--stream", "."], "[]"),
    }[case]
    proc = execute(binary, work, ["/jq", *args], input_text)
    try:
        parsed = [json.loads(line) for line in proc.stdout.splitlines() if line] if case.startswith("stream") else json.loads(proc.stdout)
    except ValueError:
        parsed = None
    return {"exit": proc.returncode, "parsed": parsed, "stdout": proc.stdout, "stderr": proc.stderr}


def main(args):
    versions = {"ninja": NINJA, "jq": JQ}
    cases = {"ninja": ["complete", "interrupt_int", "interrupt_term", "dry_run", "compdb_targets"],
             "jq": ["compact", "indent_zero", "trim", "reduce", "stream_newline", "stream_eof", "stream_empty"]}
    sources = {(a["tool"], a["tag"]): a for a in json.loads(args.assets.read_text())}
    rows = []
    for tool, tags in versions.items():
        for tag in tags:
            binary = (args.binaries / tool / tag / tool).resolve()
            asset = sources[tool, tag]
            assert hashlib.sha256(binary.read_bytes()).hexdigest() == asset["binary_sha256"]
            with tempfile.TemporaryDirectory() as tmp:
                proc = execute(binary, Path(tmp), [f"/{tool}", "--version"])
            assert proc.returncode == 0 and proc.stdout.strip() == (tag[1:] if tool == "ninja" else tag), proc.stdout
            for case in cases[tool]:
                for repeat in (1, 2, 3):
                    with tempfile.TemporaryDirectory() as temp:
                        observe = ninja_fixture if tool == "ninja" else jq_fixture
                        data = observe(binary, case, Path(temp))
                    rows.append({"tool": tool, "version": tag, "case": case, "repeat": repeat, **data})
    assert len(rows) == 123
    args.out.write_text(json.dumps({"runs": rows}, indent=2) + "\n")
    print(json.dumps(Counter(row["tool"] for row in rows)))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("binaries", "assets", "out"):
        parser.add_argument(key, type=Path)
    main(parser.parse_args())
