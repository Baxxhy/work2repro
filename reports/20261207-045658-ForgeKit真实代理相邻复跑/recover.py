"""Restore ForgeKit production files from full writes and observed text edits."""
import argparse
import ast
import hashlib
import json
from pathlib import Path
import re
import shutil

ROOT = Path(__file__).resolve().parent
STEPS = {
    1: {(10, 0): "lib/builder.sh", (11, 0): "lib/cache.sh", (11, 1): "lib/artifact.sh",
        (11, 2): "lib/reporter.sh", (11, 3): "lib/configgen.sh",
        (18, 0): "lib/manifest.sh", (33, 0): "lib/depgraph.sh"},
    2: {(30, 0): "lib/cache.sh", (32, 0): "lib/artifact.sh", (33, 0): "lib/common.sh",
        (37, 0): "lib/depgraph.sh", (47, 0): "lib/builder.sh",
        (61, 0): "lib/reporter.sh", (66, 0): "forge"},
    3: {(20, 0): "lib/cache.sh", (21, 0): "lib/common.sh"},
}
PROD = ("forge", *(f"lib/{name}.sh" for name in (
    "cache", "common", "builder", "depgraph", "manifest", "artifact", "configgen", "reporter"
)))


def command(trace, step, call=0):
    return trace["steps"][step]["tool_calls"][call]["arguments"]["keystrokes"]


def heredoc(raw):
    header, body = raw.split("\n", 1)
    marker = re.search(r"<< '([A-Z]+)'$", header)[1]
    content, sep, _ = body.partition("\n" + marker + "\n")
    if not sep:
        assert body.endswith("\n" + marker)
        content = body.removesuffix("\n" + marker)
    return content + "\n"


def literal_replaces(raw, source):
    match = re.fullmatch(r'cd /app && python3 -c "(.*)"\s*', raw, re.DOTALL)
    assert match
    # Unquote Bash's literal substitutions for a multiline double-quoted argument.
    tree = ast.parse(re.sub(r'\\(["$\\])', r'\1', match[1]).strip())
    strings = {}
    counts = []
    for statement in tree.body:
        if not isinstance(statement, ast.Assign) or not isinstance(statement.targets[0], ast.Name):
            continue
        value = statement.value
        if isinstance(value, ast.Constant) and isinstance(value.value, str):
            strings[statement.targets[0].id] = value.value
        if (isinstance(value, ast.Call) and isinstance(value.func, ast.Attribute)
                and value.func.attr == "replace"):
            assert ast.unparse(value.func.value) == "content"
            before, after = (strings[arg.id] for arg in value.args)
            counts.append(source.count(before))
            source = source.replace(before, after)
    assert counts == [1, 0], counts
    return source


def round_three(files, trace):
    text = literal_replaces(command(trace, 24), files["forge"])
    lines = text.splitlines(keepends=True)
    assert lines[379].startswith("# cmd_clean") and lines[381] == "cmd_clean() {\n"
    update = re.fullmatch(r"cd /app && sed -i '378,405c\\\n(.*)' forge\s*",
                          command(trace, 28), re.DOTALL)[1]
    replacement = update.replace("\\\n", "\n") + "\n"
    lines[377:405] = replacement.splitlines(keepends=True)
    assert lines[419] == "}\n" and lines[418] == "}\n"
    del lines[419]
    files["forge"] = "".join(lines)


def round_four(files, trace):
    depgraph = (files["lib/depgraph.sh"] + heredoc(command(trace, 44))).splitlines(keepends=True)
    fixed = heredoc(command(trace, 58))
    files["lib/depgraph.sh"] = "".join(depgraph[:312]) + fixed + "".join(depgraph[387:465])
    assert len(files["lib/depgraph.sh"].splitlines()) == 495
    files["lib/cache.sh"] += heredoc(command(trace, 45))

    forge = heredoc(command(trace, 46))
    old = 'local mode_count=$((build_all + build_changed + (package_name != "" ? 1 : 0)))'
    new = ('local mode_count=0\n    [[ $build_all -eq 1 ]] && ((mode_count++))\n'
           '    [[ $build_changed -eq 1 ]] && ((mode_count++))\n'
           '    [[ -n "$package_name" ]] && ((mode_count++))')
    assert forge.count(old) == 1
    lines = forge.replace(old, new).splitlines(keepends=True)
    assert lines[208].startswith("# cmd_build") and lines[385].startswith("# cmd_test")
    files["forge"] = "".join(lines[:208]) + heredoc(command(trace, 69)) + "".join(lines[385:])

    insertion = command(trace, 80, 2)
    match = re.search(r"i\\\n(.*)'>?\s+> /tmp/builder_fixed.sh\s*$", insertion, flags=re.DOTALL)
    assert match, insertion
    block = match[1].replace("\\\n", "\n").replace("\\/", "/") + "\n"
    anchor = "    # Execute build with BUILD_DIR overridden for profile\n"
    assert files["lib/builder.sh"].count(anchor) == 1
    files["lib/builder.sh"] = files["lib/builder.sh"].replace(anchor, block + anchor)
    assert 'artifact_path="${artifact_path/build/build/${profile}}"' in files["lib/builder.sh"]


def digest(file):
    return hashlib.sha256(file.read_bytes()).hexdigest()


def run(starter, trajectories, output):
    files = {name: (starter / name).read_text() for name in PROD}
    before = {}
    source_hashes = {}
    for round_no in range(1, 5):
        path = next(trajectories.glob(f"round-{round_no}/agent/trajectory.json"))
        source_hashes[str(round_no)] = digest(path)
        trace = json.loads(path.read_bytes())
        for (step, call), name in STEPS.get(round_no, {}).items():
            files[name] = heredoc(command(trace, step, call))
        if round_no == 3:
            round_three(files, trace)
            before = files.copy()
        if round_no == 4:
            round_four(files, trace)
    hashlist = {}
    for name, inputs in (("round3", before), ("round4", files)):
        target = output / name
        shutil.copytree(starter, target, dirs_exist_ok=True)
        for filename, content in inputs.items():
            dest = target / filename
            dest.write_text(content)
            if filename == "forge":
                dest.chmod(0o755)
        hashlist[name] = {filename: digest(target / filename) for filename in PROD}
    record = dict(trajectory_hashes=source_hashes, source_hashes=hashlist, changed=[
        k for k in PROD if hashlist["round3"][k] != hashlist["round4"][k]
    ])
    (ROOT / "恢复生产文件哈希-12-07.json").write_text(json.dumps(record, indent=2) + "\n")
    print(record["changed"])


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("starter", type=Path)
    p.add_argument("trials", type=Path)
    p.add_argument("restore_to", type=Path)
    a = p.parse_args()
    run(a.starter, a.trials, a.restore_to)
