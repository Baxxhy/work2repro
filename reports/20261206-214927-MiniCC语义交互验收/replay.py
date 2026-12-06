"""Run reference and controlled MiniCC behavior using the archived project and verified programs."""
import argparse
import csv
from itertools import product
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile

DECLARATIONS = {
    "ordinary": "let x = 10;",
    "array": "let [x] = [10];",
    "object": 'let {x} = {"x": 10};',
}
BODIES = {
    "initial": "print x;",
    "outer_to_inner": "let get = fn() { return x; }; x = 20; print get();",
    "inner_to_outer": "let set = fn() { x = 20; }; set(); print x;",
    "between_closures": "let get = fn() { return x; }; let set = fn() { x = 20; }; set(); print get();",
}


def replace_one(text, target, replacement):
    if text.count(target) != 1:
        raise ValueError(f"upstream source mismatch: {target}")
    return text.replace(target, replacement)


def make_variant(reference, target, kind, env):
    shutil.copytree(reference, target, dirs_exist_ok=True)
    header = target / "src/codegen.h"
    code = target / "src/codegen.c"
    header.write_text(replace_one(header.read_text(), "    int scope_depth;\n} Local;",
                                  "    int scope_depth;\n    int snapshot_capture;\n} Local;"))
    src = code.read_text()
    anchor = "    local->scope_depth = c->scope_depth;"
    src = replace_one(src, anchor, anchor + "\n    local->snapshot_capture = 0;")
    anchor = f"                add_local(c, node->data.destruct_{kind}.names[i]);"
    src = replace_one(src, anchor, f"""                int slot = add_local(c, node->data.destruct_{kind}.names[i]);
                if (slot >= 0) c->locals[slot].snapshot_capture = 1;""")
    anchor = "                emit(c, BC_MAKE_CELL, capture_slots[i], NULL);"
    src = replace_one(src, anchor, """                if (!saved_locals[capture_slots[i]].snapshot_capture) {
                    emit(c, BC_MAKE_CELL, capture_slots[i], NULL);
                }""")
    for symbol, flag in [("saved_locals[i].name", "saved_locals[i].snapshot_capture"), ("node->data.closure.params[i]", "0")]:
        anchor = f"                strncpy(c->locals[c->local_count].name, {symbol}, MAX_IDENT_LEN);"
        src = replace_one(src, anchor, anchor + f"\n                c->locals[c->local_count].snapshot_capture = {flag};")
    code.write_text(src)
    subprocess.run(["make", "clean"], cwd=target, env=env, check=True, capture_output=True, timeout=20)
    subprocess.run(["make"], cwd=target, env=env, check=True, capture_output=True, timeout=20)


def csv_output(path, header, rows):
    with path.open("w") as stream:
        writer = csv.writer(stream, lineterminator="\n")
        writer.writerow(header)
        writer.writerows(rows)


def official(phases, task, work, env):
    totals, failures = [], []
    for (name, app), round_number in product(phases.items(), (5, 8)):
        with tempfile.TemporaryDirectory(dir=work) as temporary:
            temp = Path(temporary)
            original = (task / f"steps/round-{round_number}/tests/test.sh").read_text()
            script = original.replace("/tmp/", str(temp) + "/").replace("/app", str(app))
            script = script.replace("/logs/verifier", str(temp / "verifier"))
            run = subprocess.run(["/bin/bash", "--noprofile", "--norc"], input=script, text=True,
                                 cwd=temp, env=dict(env, TMPDIR=temporary), capture_output=True, timeout=50)
            summary = re.search(r"^CASE_SUMMARY total_cases=(\d+) success_count=(\d+) fail_count=(\d+)$",
                                run.stdout, re.M)
            assert summary, (name, round_number, run.returncode, run.stdout[-1600:])
            totals.append([name, round_number, *map(int, summary.groups())])
            for line in run.stdout.splitlines():
                if line.startswith("CASE_RESULT ") and " status=fail " in line:
                    m = re.search(r"case_id=(\S+).*?origin_step=(\S+).*?requirement_ref=(\S+)", line)
                    failures.append([name, round_number, *m.groups()])
            (work / f"verifier-{name}-{round_number}.log").write_text(run.stdout)
    csv_output(work / "official.csv", ["binary", "round", "total", "pass", "fail"], totals)
    csv_output(work / "official-failures.csv", ["binary", "round", "case", "origin", "requirement"], failures)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("task", type=Path)
    parser.add_argument("work", type=Path)
    args = parser.parse_args()
    directory = args.work.resolve()
    env = {"PATH": os.environ["PATH"], "HOME": str(directory / "home"), "LC_ALL": "C"}
    phases = {f"round{i}": directory / f"round{i}" for i in (5, 8)}
    for kind in ("array", "object"):
        name = f"{kind}_snapshot"
        target = directory / name
        make_variant(phases["round8"], target, kind, env)
        phases[name] = target
    official(phases, args.task, directory, env)
    native = []
    with tempfile.TemporaryDirectory(dir=directory) as temporary:
        fixture = Path(temporary) / "program.mini"
        for (name, app), (binding, declaration), (action, commands) in product(
                phases.items(), DECLARATIONS.items(), BODIES.items()):
            if name == "round5" and binding != "ordinary":
                continue
            fixture.write_text(declaration + "\n" + commands + "\n")
            result = subprocess.run([str(app / "minicc"), str(fixture)], cwd=temporary,
                                    env=env, text=True, capture_output=True, timeout=5, check=True)
            value = int(result.stdout.strip())
            native.append(dict(binary=name, binding=binding, action=action,
                               expected=10 if action == "initial" else 20, printed=value))
    (directory / "native.json").write_text(json.dumps(native, indent=2))
    print(f"{len(native)} outputs")
