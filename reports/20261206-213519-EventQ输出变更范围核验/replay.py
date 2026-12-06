"""Replay selected EventQ outputs for the archived reference and safe correctness controls."""
import argparse
from collections import defaultdict
import csv
from datetime import datetime, timedelta, timezone
from itertools import pairwise, product
import json
from pathlib import Path
import re
import shutil
import subprocess
import tempfile

TIMES = {
    "flat": (0, 60, 110),
    "window": (0, 120, 180),
    "gap_only": (0, 130, 150),
    "separate": (0, 130, 190),
    "coincident": (0, 60, 360),
}
POLICIES = ("gap", "fixed-window", "hybrid")
EPOCH = datetime(2026, 3, 1, 12, tzinfo=timezone.utc)
assert int(EPOCH.timestamp()) % 180 == 0


def compile_controls(root, go, env):
    binaries = {name: root / name for name in ("round9", "round10")}
    for name, anchor, replacement in [
        ("old_summary_only", "if r10NonDefaultPolicy {", "if false && r10NonDefaultPolicy {"),
        (
            "policy_rewrites_state",
            "if cur-prev > int64(*sessionGap) {",
            """windowChanges := r10NonDefaultPolicy && (cur / int64(r10FixedWindowSeconds) != prev / int64(r10FixedWindowSeconds))
            inactivityChanges := cur-prev > int64(*sessionGap)
            if (r10SessionPolicy != "fixed-window" && inactivityChanges) || windowChanges {""",
        ),
    ]:
        target = root / f"source-{name}"
        shutil.copytree(root / "app", target, dirs_exist_ok=True)
        source = target / "internal/pipeline/ingest.go"
        old = source.read_text()
        assert old.count(anchor) == 1
        source.write_text(old.replace(anchor, replacement))
        output = root / name
        subprocess.run([str(go), "build", "-o", str(output), "./cmd/eventq"],
                       env=env, cwd=target, check=True, timeout=60)
        binaries[name] = output
    return binaries


def official(binaries, source, root, env):
    counts, failed = [], []
    for (name, binary), phase in product(binaries.items(), (9, 10)):
        with tempfile.TemporaryDirectory(dir=root) as tmp:
            directory = Path(tmp)
            script = (source / f"r{phase}-tests.sh").read_text()
            script = (script.replace("/tmp/", str(directory) + "/")
                      .replace("/logs/verifier", str(directory / "verifier"))
                      .replace("/app/eventq", str(binary)))
            run = subprocess.run(["/bin/bash", "--noprofile", "--norc"], input=script, text=True,
                                 capture_output=True, env=dict(env, TMPDIR=tmp),
                                 cwd=directory, check=True, timeout=35)
            summary = re.search(r"^CASE_SUMMARY total_cases=(\d+) success_count=(\d+) fail_count=(\d+)$",
                                run.stdout, re.M)
            assert summary, (name, phase, run.stdout[-1200:])
            counts.append([name, phase, *map(int, summary.groups())])
            for line in run.stdout.splitlines():
                if line.startswith("CASE_RESULT ") and " status=fail " in line:
                    fields = dict(re.findall(r"(case_id|origin_step|requirement_ref)=(\S+)", line))
                    failed.append([name, phase, fields["case_id"], fields["origin_step"], fields["requirement_ref"]])
            (root / f"{name}-official-r{phase}.log").write_text(run.stdout)
    with (root / "official.csv").open("w") as stream:
        writer = csv.writer(stream, lineterminator="\n")
        writer.writerow(["binary", "round", "total", "pass", "fail"])
        writer.writerows(counts)
    with (root / "official-failures.csv").open("w") as stream:
        writer = csv.writer(stream, lineterminator="\n")
        writer.writerow(["binary", "round", "case_id", "origin", "requirement"])
        writer.writerows(failed)


def ingest(binary, base, offsets, env, policy, state_in=None):
    base.mkdir()
    incoming = base / "in"
    incoming.mkdir()
    with (incoming / "events.ndjson").open("w") as stream:
        for offset in offsets:
            date = EPOCH + timedelta(seconds=offset)
            event = {"v": 1, "id": f"login{offset}", "ts": date.strftime("%Y-%m-%dT%H:%M:%SZ"),
                     "type": "login", "user_id": "shopper"}
            stream.write(json.dumps(event) + "\n")
    (base / "rates.json").write_text('{"base":"USD","days":{"2026-03-01":{"USD":1.0}}}')
    files = {key: base / path for key, path in {"output": "out.json", "rejects": "rejects.txt",
             "state-out": "state.json", "audit-log": "audit.ndjson"}.items()}
    argv = [str(binary), "ingest", "--input-dir", str(incoming), "--rates", str(base / "rates.json"),
            "--session-gap", "120", "--watermark-lag", "600"]
    for flag, file in files.items():
        argv.extend(("--" + flag, str(file)))
    if state_in:
        argv.extend(("--state-in", str(state_in)))
    if policy != "gap":
        argv.extend(("--session-policy", policy, "--fixed-window-seconds", "180"))
    subprocess.run(argv, env=dict(env, TMPDIR=str(base)), cwd=base, check=True,
                   capture_output=True, timeout=10)
    return {flag: file.read_bytes() for flag, file in files.items()}


def expected(offsets, policy, warm):
    audit = [2 if warm else 1]
    summary_total = 1
    for a, b in pairwise(offsets):
        gap = b - a > 120
        window = b // 180 != a // 180
        audit.append(audit[-1] + gap)
        summary_total += {"gap": gap, "fixed-window": window, "hybrid": gap or window}[policy]
    return summary_total, audit[-1], audit


def observations(result):
    summary = json.loads(result["output"])
    state = json.loads(result["state-out"])
    audit = [json.loads(line) for line in result["audit-log"].splitlines()]
    indices = [line["session_index"] for line in audit if "session_index" in line]
    assert len(indices) == 3, audit
    assert len(state["open_sessions"]) == 1
    return summary["sessions"]["total"], state["open_sessions"][0]["session_index"], indices


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("sources", type=Path)
    parser.add_argument("go", type=Path)
    parser.add_argument("workspace", type=Path)
    args = parser.parse_args()
    root = args.workspace.resolve()
    env = dict(PATH="/usr/bin:/bin", HOME=str(root / "home"), LC_ALL="C", GOCACHE=str(root / "cache"),
               GOTOOLCHAIN="local", GOPROXY="off", GOSUMDB="off", GOFLAGS="-buildvcs=false")
    binaries = compile_controls(root, args.go, env)
    official(binaries, args.sources, root, env)
    results = defaultdict(dict)
    with tempfile.TemporaryDirectory(dir=root) as directory:
        fixture = Path(directory)
        for name, binary in binaries.items():
            seed = fixture / (name + "-seed")
            ingest(binary, seed, (-240,), env, "gap")
            for (label, offsets), warm, policy in product(TIMES.items(), (False, True), POLICIES):
                if name == "round9" and policy != "gap":
                    continue
                tag = f"{name}-{label}-{warm}-{policy}"
                actual = ingest(binary, fixture / tag, offsets, env, policy,
                                seed / "state.json" if warm else None)
                results[label, warm, policy][name] = actual
    for (label, warm, policy), actual in results.items():
        normal = actual["round10"]
        assert observations(normal) == expected(TIMES[label], policy, warm)
        if policy == "gap":
            assert normal == actual["round9"]
        else:
            gap = results[label, warm, "gap"]["round10"]
            assert all(normal[key] == gap[key] for key in ("state-out", "audit-log", "rejects"))
            a, b = json.loads(normal["output"]), json.loads(gap["output"])
            del a["sessions"]["total"], b["sessions"]["total"]
            assert a == b
    output = []
    for (label, warm, policy), actual in results.items():
        for name, contents in actual.items():
            summary, last, audit = observations(contents)
            output.append({"timeline": label, "warm": warm, "policy": policy, "binary": name,
                           "summary_total": summary, "open_index": last, "audit_indices": audit})
    (root / "native.json").write_text(json.dumps(output, indent=2))
    print(f"{len(output)} raw executions")
