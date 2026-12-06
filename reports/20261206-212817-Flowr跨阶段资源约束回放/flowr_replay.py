"""Build the two exact upstream Flowr Go sources and replay synthetic scheduling control cases."""
import argparse
import csv
import hashlib
from itertools import product
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile


def read_solution(directory, round_number):
    data = (directory / f"round{round_number}-solve.sh").read_text()
    matches = re.findall(r"^cat > cmd/flowr/main.go <<'GO_EOF'\n(.*?)\nGO_EOF$", data, re.M | re.S)
    if len(matches) != 1:
        raise ValueError(f"unexpected code payload in round {round_number}")
    return matches[0] + "\n"


def make_binaries(source, go, module_cache, work):
    r1, r2 = (read_solution(source, n) for n in (1, 2))
    changes = {
        "no_parallel_cap": "\t\t\t\t\tif running >= opts.maxPar {\n\t\t\t\t\t\tbreak\n\t\t\t\t\t}\n",
        "no_cpu_cap": "\t\t\t\t\t\tif usedCPU+st.UsesCPU > poolCPU {\n\t\t\t\t\t\t\tcontinue\n\t\t\t\t\t\t}\n",
    }
    variants = {"round1": r1, "round2": r2}
    for name, code in changes.items():
        assert r2.count(code) == 1, name
        variants[name] = r2.replace(code, "")
    home = work / "home"
    home.mkdir(exist_ok=True)
    env = dict(PATH="/usr/bin:/bin", HOME=str(home), LC_ALL="C",
               GOMODCACHE=str(module_cache), GOCACHE=str(work / "gocache"),
               GOPROXY="off", GOSUMDB="off", GOTOOLCHAIN="local")
    bins = {}
    for name, code in variants.items():
        dest = work / name
        dest.mkdir(exist_ok=True)
        (dest / "go.mod").write_text("module flowr\n\ngo 1.22\n\nrequire gopkg.in/yaml.v3 v3.0.1\n")
        (dest / "main.go").write_text(code)
        binary = dest / "flowr"
        subprocess.run([str(go), "build", "-buildvcs=false", "-mod=mod", "-o", str(binary), "."], cwd=dest, env=env, check=True)
        bins[name] = binary
        print(name, hashlib.sha256(code.encode()).hexdigest(), file=sys.stderr)
    return bins, env


def run_verifiers(source, bins, env, work):
    rows = []
    for name, binary in bins.items():
        for round_number in (1, 2):
            with tempfile.TemporaryDirectory(dir=work) as directory:
                isolated = Path(directory)
                script = (source / f"round{round_number}-test.sh").read_text()
                script = script.replace("/tmp/", str(isolated) + "/").replace("/logs/verifier", str(isolated / "verifier"))
                run = subprocess.run(
                    ["/bin/bash", "--noprofile", "--norc"], cwd=isolated, input=script, text=True,
                    capture_output=True, env=dict(env, PATH=f"{binary.parent}:{env['PATH']}", TMPDIR=directory),
                    timeout=55, check=True,
                )
                result = re.search(r"^CASE_SUMMARY total_cases=(\d+) success_count=(\d+) fail_count=(\d+)$",
                                   run.stdout, re.MULTILINE)
                assert result, run.stdout[-1000:]
                rows.append([name, round_number, *map(int, result.groups())])
                (work / f"{name}-verifier-{round_number}.log").write_text(run.stdout)
    return rows


def workflow(cpu_pool, dependency):
    steps = [{"name": name, "cmd": "sleep 0.35", "uses": {"cpu": 1}} for name in ("a", "b", "c")]
    if dependency:
        steps[-1]["needs"] = ["a", "b"]
    # The CLI's YAML parser accepts JSON as a YAML subset.
    return {"version": 1, "resources": {"cpu": cpu_pool}, "steps": steps}


def observe(binary, env, work, limit, cpu, dependency):
    with tempfile.TemporaryDirectory(dir=work) as directory:
        cwd = Path(directory)
        (cwd / "config.yaml").write_text(json.dumps(workflow(cpu, dependency)))
        subprocess.run([str(binary), "run", "config.yaml", "--max-parallel", str(limit),
                        "--run-id", "trial"], cwd=cwd, env=dict(env, TMPDIR=directory),
                       capture_output=True, text=True, timeout=8, check=True)
        run = cwd / ".flowr/runs/trial"
        events = [json.loads(line) for line in (run / "events.ndjson").read_text().splitlines()]
        active = set()
        peak = 0
        for event in events:
            if event["event"] == "step_started":
                assert event["step"] not in active
                active.add(event["step"])
                peak = max(peak, len(active))
            elif event["event"] == "step_finished":
                active.remove(event["step"])
        assert not active
        report = json.loads((run / "report.json").read_text())
        return peak, report["resource_stats"]["peak_cpu"]


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("go", type=Path)
    parser.add_argument("module_cache", type=Path)
    parser.add_argument("work", type=Path)
    parser.add_argument("--verifiers", action="store_true")
    args = parser.parse_args()
    args.work.mkdir(exist_ok=True)
    bins, env = make_binaries(args.source, args.go, args.module_cache, args.work)
    if args.verifiers:
        rows = run_verifiers(args.source, bins, env, args.work)
        with (args.work / "verifiers.csv").open("w") as stream:
            writer = csv.writer(stream, lineterminator="\n")
            writer.writerow(["binary", "verifier_round", "total", "pass", "fail"])
            writer.writerows(rows)
    writer = csv.writer(sys.stdout, lineterminator="\n")
    writer.writerow(["binary", "repeat", "max_parallel", "cpu", "dependent", "expected_peak", "observed_peak", "reported_cpu"])
    for name in ("round2", "no_parallel_cap", "no_cpu_cap"):
        for repetition, limit, cpu, dependency in product(range(1, 4), (1, 3), (1, 3), (False, True)):
            expected = min(limit, cpu, 2 if dependency else 3)
            peak, reported_cpu = observe(bins[name], env, args.work, limit, cpu, dependency)
            writer.writerow([name, repetition, limit, cpu, dependency, expected, peak, reported_cpu])
