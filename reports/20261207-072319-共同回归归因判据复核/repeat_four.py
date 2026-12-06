"""Repeat four single-observation witnesses with frozen inputs and existing binaries."""
import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
import re
import sys
import subprocess
import tempfile


def load(path):
    sys.path.insert(0, str(path.parent.resolve()))
    spec = importlib.util.spec_from_file_location(path.stem, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def sha(data):
    return hashlib.sha256(data).hexdigest()


def install_inputs(args):
    root = args.diagnostics
    job = load(next(root.glob("20261207-025604*/evaluate.py")))
    ml = load(next(root.glob("20261207-032858*/score_mlreport.py")))
    mini = load(next(root.glob("20261207-030622*/score.py")))
    num = load(next(root.glob("20261207-052948*/replay.py")))
    script = args.ml_task / "steps/round-1/tests/test.sh"
    fixture = json.loads(re.search(r"(?s)cat > /tmp/test1_input/manifest\.json << 'MANIFEST_EOF'\n(.*?)\nMANIFEST_EOF",
                                   script.read_text())[1])
    program = (args.mini_fixtures / "tests/programs/todo_nested_calls.mini").read_text()
    expected = (args.mini_fixtures / "tests/expected/todo_nested_calls.expected").read_text().splitlines()
    num_command = num.get_commands()
    return job, ml, mini, num, fixture, program, expected, num_command


def main(args):
    job, ml, mini, num, fixture, program, expected, cmd = install_inputs(args)
    results = {}
    for name, versions, builds, executable in (
        ("JobForge", ("round2", "round3"), args.job_builds, "jobforge"),
        ("mlreport", ("round1", "round2"), args.ml_builds, "mlreport"),
        ("MiniCC", ("round6_clean", "round7_incremental", "round7_clean"), args.mini_builds, "minicc"),
        ("NumeriForge", ("round2", "round3"), args.num_builds, "numeriforge"),
    ):
        data = {}
        for version in versions:
            binary = (builds / version / executable).resolve()
            digest = sha(binary.read_bytes())
            batches = []
            for _ in range(3):
                if name == "JobForge":
                    run = job.observe(binary, job.WITNESSES[0])
                    assert run["returncode"] == 0 and "top_keys" in run
                    actual = run["top_keys"]
                    result = set(actual) == {"on_failure", "jobs"}
                elif name == "mlreport":
                    run = ml.observe(binary, fixture, None if version == "round1" else 0)
                    assert run["exit"] == 0
                    actual = run["report"]["metrics"]["auc_roc"]
                    result = abs(actual - 0.92) < 1e-6
                elif name == "MiniCC":
                    run = mini.execute(binary, program)
                    assert run["exit_code"] == 0
                    actual = run["stdout"].splitlines()
                    result = actual == expected
                else:
                    with tempfile.TemporaryDirectory() as tmp:
                        work = Path(tmp)
                        (work / "numeriforge").write_bytes(binary.read_bytes())
                        (work / "numeriforge").chmod(0o755)
                        pair = [num.observe(work, args.sdk, "pi_estimate", cmd[key], key) for key in ("OUT1", "OUT2")]
                    actual = [row["observed_field"] for row in pair]
                    assert all(row["exit"] == 0 for row in pair) and pair[0]["vector_bits"] == pair[1]["vector_bits"]
                    result = bool(actual[0]) and actual[0] == actual[1]
                batches.append({"observed": actual, "passed": result})
            assert batches[0] == batches[1] == batches[2], (name, version, batches)
            assert all(row["passed"] == (version in {"round1", "round6_clean", "round7_clean"} or
                                         version == "round2" and name != "mlreport") for row in batches)
            data[version] = {"binary_sha256": digest, "runs": batches}
        results[name] = data
    args.output.write_text(json.dumps({"results": results,
        "mlreport_input": sha(json.dumps(fixture).encode()),
        "minicc_program": sha(program.encode()),
        "numeriforge_commands": sha(json.dumps([cmd["OUT1"], cmd["OUT2"]]).encode())}, indent=2) + "\n")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for key in ("diagnostics", "job_builds", "ml_builds", "ml_task", "mini_builds", "mini_fixtures", "num_builds", "sdk", "output"):
        p.add_argument(key, type=Path)
    main(p.parse_args())
