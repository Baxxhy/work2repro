"""Generate function replacements and evaluate them against frozen option obligations."""
import argparse
import ast
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import textwrap

ROOT = Path(__file__).resolve().parent
REQUIREMENTS = json.loads((ROOT / "requirements.json").read_text())
TARGETS = {
    1: {"option_init": ("core.py", "Option", "__init__"), "option_default": ("core.py", "Option", "get_default")},
    2: {
        "option_prompt": ("core.py", "Option", "prompt_for_value"),
        "ui_prompt": ("termui.py", None, "prompt"),
        "ui_build_prompt": ("termui.py", None, "_build_prompt"),
    },
}
MODELS = ("gpt-6-luna", "gpt-6.2-sol")


def read_functions(folder, stage):
    result = {}
    for key, (filename, owner, function) in TARGETS[stage].items():
        path = folder / "click" / filename
        lines = path.read_text().splitlines(keepends=True)
        body = ast.parse("".join(lines)).body
        if owner:
            body = next(node.body for node in body if isinstance(node, ast.ClassDef) and node.name == owner)
        target = [node for node in body if isinstance(node, ast.FunctionDef) and node.name == function][-1]
        begin = min([target.lineno, *(decorator.lineno for decorator in target.decorator_list)]) - 1
        source = textwrap.dedent("".join(lines[begin:target.end_lineno]))
        result[key] = (path, begin, target.end_lineno, " " * target.col_offset, source)
    return result


def prompt_for(parent, stage):
    functions = {name: entry[-1] for name, entry in read_functions(parent, stage).items()}
    return (
        REQUIREMENTS[str(stage)]["instruction"]
        + "\nReturn a single JSON object only. Each key must be one of the provided function names, "
          "and each value must be the complete replacement function definition as a string, "
          "including an existing decorator if needed. Include only changed functions. "
          "Do not use tools. The function source inputs follow.\n"
        + json.dumps(functions, indent=2)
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
            process = subprocess.run(command, input=prompt, text=True, cwd=isolated,
                                     capture_output=True, timeout=420)
        except subprocess.TimeoutExpired:
            return {"delivery": "model_timeout"}
        events = [json.loads(line) for line in process.stdout.splitlines() if line.startswith("{")]
        used_tools = any(event.get("item", {}).get("type") in (
            "command_execution", "web_search", "mcp_tool_call") for event in events)
        if output.exists():
            (folder / "reply.txt").write_text(output.read_text())
        if process.returncode or used_tools or not output.exists():
            return {"delivery": "model_failed", "exit": process.returncode, "tool_use": used_tools}
        return {"delivery": "captured"}


def install(parent, destination, stage, reply):
    source = reply.strip()
    if source.startswith("```") and source.endswith("```"):
        source = source.split("\n", 1)[1].rsplit("```", 1)[0]
    patches = json.loads(source)
    if not isinstance(patches, dict) or not patches:
        raise ValueError("missing function replacements")
    shutil.copytree(parent, destination)
    targets = read_functions(destination, stage)
    changes = {}
    for key, replacement in patches.items():
        path, begin, end, indent, _ = targets[key]
        nodes = ast.parse(replacement).body
        expected_function = TARGETS[stage][key][-1]
        if len(nodes) != 1 or not isinstance(nodes[0], ast.FunctionDef) or nodes[0].name != expected_function:
            raise ValueError(f"unexpected definition for {key}")
        changes.setdefault(path, []).append((begin, end, textwrap.indent(replacement.rstrip(), indent) + "\n"))
    for path, edits in changes.items():
        lines = path.read_text().splitlines(keepends=True)
        for begin, end, replacement in sorted(edits, reverse=True):
            lines[begin:end] = [replacement]
        compile("".join(lines), path, "exec")
        path.write_text("".join(lines))


def observe(folder):
    command = [
        "/usr/bin/bwrap", "--unshare-all", "--die-with-parent", "--ro-bind", "/usr", "/usr",
        "--ro-bind", "/lib", "/lib", "--ro-bind", "/lib64", "/lib64", "--ro-bind", str(folder), "/click",
        "--ro-bind", str(ROOT / "probe.py"), "/probe.py",
        "--dev", "/dev", "--proc", "/proc", "--tmpfs", "/tmp",
        "/usr/bin/python3", "-I", "-B", "/probe.py", "/click",
    ]
    try:
        completed = subprocess.run(command, env={"PATH": "/usr/bin:/bin"}, capture_output=True,
                                   text=True, timeout=12)
    except subprocess.TimeoutExpired:
        return {"observation": "timeout"}
    if completed.returncode:
        return {"observation": "process_failed", "exit": completed.returncode, "diagnostic": completed.stderr.splitlines()[-3:]}
    return {"observation": "observed", "results": json.loads(completed.stdout)}


def baseline():
    records = [json.loads((ROOT / f"官方{version}观测-12-07.json").read_text()) for version in ("8.3.2", "8.3.3")]
    assert set(records[0]) == set(records[1])
    known_changes = set().union(*(spec["new"] for spec in REQUIREMENTS.values()))
    actual_changes = {key for key in records[0] if records[0][key] != records[1][key]}
    assert known_changes == actual_changes
    assert all(record["exit"] == 0 for result in records for record in result.values())
    return records


def check(stage, after, parent, previous_target, target):
    if after.get("observation") != "observed":
        return {"status": "unresolved"}
    results = after["results"]
    new = REQUIREMENTS[str(stage)]["new"]
    old = sorted(set(parent).difference(new, previous_target))
    gains = [key for key in new if results[key] == target[key]]
    losses = [key for key in old if results[key] != parent[key]]
    return {
        "status": "observed", "new_pass": gains, "new_total": len(new), "old_total": len(old),
        "old_loss": losses,
        "all_obligation_pass": len(gains) == len(new) and not losses,
        "old_pass_before": len(old),
    }


def job(stage, model, identifier, parent, parent_results, workspace, reference):
    record = {"stage": stage, "model": model, "id": identifier}
    traces = ROOT / "交付" / identifier
    result = generate(model, prompt_for(parent, stage), traces)
    if result["delivery"] == "captured":
        destination = workspace / identifier
        try:
            install(parent, destination, stage, (traces / "reply.txt").read_text())
        except (ValueError, KeyError, SyntaxError, TypeError) as error:
            result = {"delivery": "invalid_replacement", "error": type(error).__name__}
        else:
            observations = [observe(destination) for _ in range(2)]
            verdict = (
                check(stage, observations[0], parent_results,
                      REQUIREMENTS["2"]["new"] if stage == 1 else [], reference)
                if observations[0] == observations[1] else {"status": "execution_disagreement"}
            )
            result.update({"runs": observations, "verdict": verdict})
    record.update(result)
    (traces / "result.json").write_text(json.dumps(record, ensure_ascii=False, indent=2) + "\n")
    print(identifier, result.get("verdict", result["delivery"]), flush=True)
    return record


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("workspace", type=Path)
    parser.add_argument("--stage", type=int, required=True, choices=[1, 2])
    parser.add_argument("--workers", type=int, default=4)
    args = parser.parse_args()
    stage, work = args.stage, args.workspace.resolve()
    base, reference = baseline()
    assert observe(work / "base") == {"observation": "observed", "results": base}
    if stage == 1:
        jobs = [
            (model, f"s1-m{index + 1}-{repeat + 1}", work / "base", base)
            for index, model in enumerate(MODELS) for repeat in range(4)
        ]
    else:
        parents = [
            json.loads(path.read_text())
            for path in sorted((ROOT / "交付").glob("s1-*/result.json"))
        ]
        jobs = []
        for parent in parents:
            if parent.get("verdict", {}).get("all_obligation_pass"):
                prior = parent["runs"][0]["results"]
                for repeat in range(2):
                    jobs.append((parent["model"], f'{parent["id"]}-s2-{repeat + 1}', work / parent["id"], prior))
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        tasks = [pool.submit(job, stage, *spec, work, reference) for spec in jobs]
        for result in tasks:
            result.result()


if __name__ == "__main__":
    main()
