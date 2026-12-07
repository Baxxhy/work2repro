"""Generate successive local attrs changes and replay frozen constructor obligations."""
import argparse
import ast
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import shutil
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parent
INSTRUCTIONS = json.loads((ROOT / "requirements.json").read_text())
VERSIONS = ("25.3.0", "25.4.0", "26.1.0")
MODELS = ("gpt-6-luna", "gpt-6.2-sol")
INIT = ("_make_init_script", "_attrs_to_init_script")
TARGETS = {1: INIT, 2: ("_transform_attrs", "_default_init_alias_for", *INIT)}


def functions(installation, stage):
    path = installation / "attr/_make.py"
    lines = path.read_text().splitlines(keepends=True)
    nodes = {node.name: node for node in ast.parse("".join(lines)).body if isinstance(node, ast.FunctionDef)}
    return {
        name: (nodes[name].lineno - 1, nodes[name].end_lineno,
               "".join(lines[nodes[name].lineno - 1:nodes[name].end_lineno]))
        for name in TARGETS[stage]
    }


def make_prompt(installation, stage):
    blocks = "\n".join(f"\n--- {name} ---\n{region[2]}" for name, region in functions(installation, stage).items())
    return (
        INSTRUCTIONS[str(stage)]
        + '\nReturn only a JSON array of small exact textual edits. Each item must have "function", "old", '
          'and "new" keys. "old" is an exact unique source substring of that named function; '
          'include enough unchanged context and all indentation. "new" replaces it. '
          'Avoid overlapping edits. Only the provided functions can be edited. Do not use tools.\n'
        + blocks
    )


def generate(model, prompt, folder):
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "prompt.txt").write_text(prompt)
    with tempfile.TemporaryDirectory() as isolated:
        output = Path(isolated) / "output"
        command = [
            "codex", "exec", "--skip-git-repo-check", "--ignore-user-config", "--ephemeral",
            "--model", model, "-s", "read-only", "-c", 'model_reasoning_effort="medium"',
            "-c", 'web_search="disabled"', "-c", "features.multi_agent=false",
            "-c", "features.apps=false", "--json", "-o", str(output), "-",
        ]
        try:
            result = subprocess.run(command, input=prompt, text=True, cwd=isolated,
                                    capture_output=True, timeout=420)
        except subprocess.TimeoutExpired:
            return {"delivery": "model_timeout"}
        events = [json.loads(line) for line in result.stdout.splitlines() if line.startswith("{")]
        used_tools = any(event.get("item", {}).get("type") in (
            "command_execution", "web_search", "mcp_tool_call") for event in events)
        if output.exists():
            (folder / "reply.txt").write_text(output.read_text())
        if result.returncode or used_tools or not output.exists():
            return {"delivery": "model_failed", "exit": result.returncode, "tool_use": used_tools}
        return {"delivery": "captured"}


def replacements(reply):
    text = reply.strip()
    if text.startswith("```") and text.endswith("```"):
        text = text.split("\n", 1)[1].rsplit("```", 1)[0]
    edits = json.loads(text)
    if not isinstance(edits, list) or not edits:
        raise ValueError("empty or malformed edit list")
    return edits


def install(parent, destination, stage, reply):
    original = functions(parent, stage)
    changes = {}
    for entry in replacements(reply):
        name, old, new = entry["function"], entry["old"], entry["new"]
        _, _, body = original[name]
        current = changes.get(name, body)
        if not old or current.count(old) != 1:
            raise ValueError(f"nonunique or absent context in {name}")
        changes[name] = current.replace(old, new, 1)
    for name, code in changes.items():
        node, = ast.parse(code).body
        if not isinstance(node, ast.FunctionDef) or node.name != name:
            raise ValueError("edits must preserve the named function")
    path = parent / "attr/_make.py"
    lines = path.read_text().splitlines(keepends=True)
    for name in sorted(changes, key=lambda item: original[item][0], reverse=True):
        start, end, _ = original[name]
        lines[start:end] = [changes[name].rstrip() + "\n"]
    result = "".join(lines)
    compile(result, path, "exec")
    shutil.copytree(parent, destination)
    (destination / "attr/_make.py").write_text(result)


def observe(folder):
    command = [
        "/usr/bin/bwrap", "--unshare-all", "--die-with-parent", "--ro-bind", "/usr", "/usr",
        "--ro-bind", "/lib", "/lib", "--ro-bind", "/lib64", "/lib64", "--ro-bind", str(folder), "/subject",
        "--ro-bind", str(ROOT / "probe.py"), "/probe.py", "--dev", "/dev", "--proc", "/proc",
        "--tmpfs", "/tmp", "/usr/bin/python3", "-I", "-B", "/probe.py", "/subject",
    ]
    try:
        result = subprocess.run(command, env={"PATH": "/usr/bin:/bin"}, capture_output=True,
                                text=True, timeout=20)
    except subprocess.TimeoutExpired:
        return {"observation": "timeout"}
    if result.returncode:
        return {"observation": "process_failed", "exit": result.returncode,
                "diagnostic": result.stderr.splitlines()[-3:]}
    return {"observation": "observed", "results": json.loads(result.stdout)}


def reference():
    return tuple(json.loads((ROOT / f"官方{version}观测-12-07.json").read_text()) for version in VERSIONS)


def fields(observation):
    return {
        (case, field): value for case, outcomes in observation.items() for field, value in outcomes.items()
    }


def stage_one(current, before, expected):
    actual, initial, fixed = (fields(version) for version in (current, before, expected))
    target = {key for key in initial.keys() | fixed.keys() if initial.get(key) != fixed.get(key)}
    retained = initial.keys() - target
    gained = {key for key in target if actual.get(key) == fixed.get(key)}
    losses = {key for key in retained if actual.get(key) != initial.get(key)}
    return {
        "target_passes": len(gained), "target_total": len(target), "retained_total": len(retained),
        "retained_losses": sorted(losses), "eligible": actual == fixed,
    }


def job(stage, model, identifier, parent, prior, workspace, references):
    traces = ROOT / "交付" / identifier
    record = {"stage": stage, "model": model, "id": identifier, "parent": parent.name}
    result = generate(model, make_prompt(parent, stage), traces)
    if result["delivery"] == "captured":
        destination = workspace / identifier
        try:
            install(parent, destination, stage, (traces / "reply.txt").read_text())
        except (ValueError, KeyError, SyntaxError, TypeError) as error:
            result = {"delivery": "invalid_edit", "error": type(error).__name__, "detail": str(error)[:150]}
        else:
            observations = [observe(destination) for _ in range(2)]
            result["runs"] = observations
            if stage == 1 and observations[0] == observations[1] and observations[0]["observation"] == "observed":
                result["stage1"] = stage_one(observations[0]["results"], prior, references[1])
    record.update(result)
    (traces / "result.json").write_text(json.dumps(record, ensure_ascii=False, indent=2) + "\n")
    print(identifier, result["delivery"], result.get("stage1", ""), flush=True)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("workspace", type=Path)
    parser.add_argument("--stage", type=int, required=True, choices=[1, 2])
    parser.add_argument("--workers", default=4, type=int)
    args = parser.parse_args()
    stage, work = args.stage, args.workspace.resolve()
    refs = reference()
    assert observe(work / "base") == {"observation": "observed", "results": refs[0]}
    if stage == 1:
        jobs = [
            (model, f"s1-m{index + 1}-{repeat + 1}", work / "base", refs[0])
            for index, model in enumerate(MODELS) for repeat in range(4)
        ]
    else:
        parents = [json.loads(path.read_text()) for path in sorted((ROOT / "交付").glob("s1-m?-?/result.json"))]
        assert len(parents) == 8
        jobs = [
            (parent["model"], f"{parent['id']}-s2-{repeat + 1}", work / parent["id"], parent["runs"][0]["results"])
            for parent in parents if parent.get("stage1", {}).get("eligible") for repeat in range(2)
        ]
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        tasks = [pool.submit(job, stage, *spec, work, refs) for spec in jobs]
        for task in tasks:
            task.result()


if __name__ == "__main__":
    main()
