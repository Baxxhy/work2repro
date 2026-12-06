"""Replay MiniCC clean/incremental builds, isolate reused objects, and run archived acceptance checks."""
import argparse
import csv
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile

HERE = Path(__file__).resolve().parent
ENV = {"PATH":"/usr/bin:/bin","LC_ALL":"C"}
PROGRAM = re.compile(r'^CASE_RESULT case_id=(\S+) origin_step=(\S+) requirement_ref=(\S+) case_type=(\S+) '
                     r'status=(\S+) intent=.*? scenario="([^"]+)"')
WRAPPER = """#!/bin/bash
if [ "$1" != /dev/stdin ]; then
    exec /app/minicc-bin "$@"
fi
f=$(mktemp /tmp/minicc-program.XXXXXX) || exit 126
trap 'rm -f "$f"' EXIT
cat >"$f"
/app/minicc-bin "$f"
"""


def build(path):
    result = subprocess.run(["make", "--no-print-directory"], cwd=path, env=ENV, check=True,
                            text=True, capture_output=True, timeout=25)
    return re.findall(r" -c -o src/(\w+\.o) ", result.stdout)


def copy_sources(source, target):
    for path in sorted((source / "src").glob("*.[ch]")):
        dest = target / "src" / path.name
        if not dest.exists() or dest.read_bytes() != path.read_bytes():
            shutil.copyfile(path, dest)


def capture(work, script, tests, wrapper):
    with tempfile.TemporaryDirectory() as scratch:
        command = ["bwrap", "--unshare-user", "--unshare-pid", "--die-with-parent", "--new-session",
                   "--ro-bind", "/usr", "/usr", "--symlink", "usr/bin", "/bin",
                   "--symlink", "usr/lib", "/lib", "--symlink", "usr/lib64", "/lib64",
                   "--dev", "/dev", "--tmpfs", "/tmp", "--bind", scratch, "/logs", "--dir", "/app",
                   "--ro-bind", str(work / "minicc"), "/app/minicc-bin", "--ro-bind", str(wrapper), "/app/minicc",
                   "--ro-bind", str(tests), "/app/tests", "--ro-bind", str(script), "/verifier.sh",
                   "--chdir", "/app", "/bin/bash", "/verifier.sh"]
        result = subprocess.run(command, env=ENV, text=True, capture_output=True, timeout=30)
        output = result.stdout
        if result.returncode or 'CASE_SUMMARY total_cases=' not in output:
            raise RuntimeError((result.returncode, result.stderr))
        rows = [match.groups() for line in output.splitlines() if (match := PROGRAM.match(line))]
        recorded = re.search(r"CASE_SUMMARY total_cases=(\d+) success_count=(\d+) fail_count=(\d+)", output)
        assert int(recorded[1]) == len(rows) and int(recorded[2]) == sum(row[4]=="success" for row in rows)
        witnesses = [line for line in output.splitlines() if line.startswith("CASE_RESULT") and any(
            f'scenario="{name}"' in line for name in ("todo_nested_calls", "if_else", "deeply nested function throw"))]
        return rows, witnesses


def write_csv(file, header, rows):
    with (HERE / file).open("w") as stream:
        writer = csv.writer(stream, lineterminator="\n")
        writer.writerow(header)
        writer.writerows(rows)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("task", type=Path)
    parser.add_argument("snapshots", type=Path)
    parser.add_argument("work", type=Path)
    args = parser.parse_args()
    starter = args.task / "environment/app"
    wrapper = args.work / "minicc-wrapper"
    wrapper.write_text(WRAPPER)
    wrapper.chmod(0o755)
    configurations = {"round6_clean": None, "round7_incremental": (), "round7_main_only": ("main",),
                      "round7_ast_only": ("ast",), "round7_both": ("main","ast"),
                      "round7_clean": None, "round7_header_dependencies": ()}
    summaries, all_rows, evidence, compiled = [], [], {}, []
    cases = {number: args.task / f"steps/round-{number}/tests/test.sh" for number in (6,7)}
    for name, remove in configurations.items():
        work = args.work / name
        (work / "src").mkdir(parents=True)
        shutil.copyfile(starter / "Makefile", work / "Makefile")
        if name == "round7_header_dependencies":
            makefile = work / "Makefile"
            makefile.write_text(makefile.read_text().replace("-D_GNU_SOURCE", "-D_GNU_SOURCE -MMD -MP") +
                                "\n-include $(OBJS:.o=.d)\n")
        if name == "round6_clean" or remove is not None:
            copy_sources(args.snapshots / "round6", work)
            first_build = build(work)
            assert len(first_build) == 6
        if name != "round6_clean":
            copy_sources(args.snapshots / "round7", work)
            for item in remove or ():
                (work / "src" / f"{item}.o").unlink()
            changed = build(work)
        else:
            changed = first_build
        manifest = hashlib.sha256()
        for source in sorted((work / "src").glob("*.[ch]")):
            manifest.update(source.name.encode()+b"\0"+source.read_bytes())
        compiled.append([name, manifest.hexdigest(), *[" ".join(changed), 6-len(changed)]])
        for verifier, script in cases.items():
            rows, witnesses = capture(work, script, starter / "tests", wrapper)
            all_rows.extend([name, verifier, *row] for row in rows)
            evidence[f"{name}-{verifier}"] = witnesses
            added = [row for row in rows if row[1] == f"round-{verifier}"]
            older = [row for row in rows if row[1] != f"round-{verifier}"]
            new_pass = sum(row[4]=="success" for row in added)
            old_pass = sum(row[4]=="success" for row in older)
            summaries.append([name, verifier, new_pass, len(added), old_pass, len(older)])
        print(compiled[-1], summaries[-2:], flush=True)
    write_csv("构建配置与编译单元-12-07.csv", ["implementation","source_sha256","recompiled","retained_objects"], compiled)
    write_csv("官方用例逐配置验收-12-07.csv",
              ["implementation","verifier","case_id","origin","requirement","type","status","scenario"], all_rows)
    write_csv("新旧用例通过数-12-07.csv", ["implementation","verifier","new_pass","new_total","old_pass","old_total"], summaries)
    (HERE / "嵌套与分支原始观测-12-07.json").write_text(json.dumps(evidence, indent=2) + "\n")


if __name__ == "__main__":
    main()
