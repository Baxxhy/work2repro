"""Post-hoc controls for localized editing and two rejected second-stage outputs."""
import argparse
import ast
import json
from pathlib import Path
import re
from textwrap import indent

from evaluate import ROOT, TARGET, compare, run_patch, validator

BRANCH = """from enum import Enum

if self.choices and all(isinstance(choice, Enum) for choice in self.choices):
    from click.shell_completion import CompletionItem

    tokens = [self.normalize_choice(choice, ctx) for choice in self.choices]
    if self.case_sensitive:
        return [CompletionItem(token) for token in tokens if token.startswith(incomplete)]
    folded = incomplete.lower()
    return [CompletionItem(token) for token in tokens if token.lower().startswith(folded)]

"""


def shell_insertion(code):
    cls = next(node for node in ast.parse(code).body if isinstance(node, ast.ClassDef))
    fn = next(node for node in cls.body if isinstance(node, ast.FunctionDef) and node.name == "shell_complete")
    index = fn.body[1].lineno if ast.get_docstring(fn) is not None else fn.body[0].lineno
    prefix = " " * fn.body[0].col_offset
    return index - 1, prefix


def add_branch(code):
    lines = code.splitlines(keepends=True)
    index, prefix = shell_insertion(code)
    lines.insert(index, indent(BRANCH, prefix))
    return "".join(lines)


def fix_local_import(code):
    root = ast.parse(code)
    node = next(node for node in root.body if isinstance(node, ast.ImportFrom)
                and node.module == "click.shell_completion")
    assert [item.name for item in node.names] == ["CompletionItem"] and node.lineno == node.end_lineno
    index, prefix = shell_insertion(code)
    lines = code.splitlines(keepends=True)
    lines.insert(index, indent(lines[node.lineno - 1], prefix))
    del lines[node.lineno - 1]
    return "".join(lines)


def extract_code_from_text(raw):
    match = re.fullmatch(r"```text\s*\n.*?\n(import typing as t\s*\n\s*class Choice\(ParamType\):[\s\S]+?)\n```\s*", raw, flags=re.DOTALL)
    if not match:
        raise ValueError("Expected the documented standalone code preceded by commentary")
    return match[1]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("previous", type=Path)
    parser.add_argument("wheels", type=Path)
    args = parser.parse_args()
    parse = validator(args.previous)
    official = json.loads((ROOT / "官方四版逐项回执-12-07.json").read_text())
    rows = []
    def run(identifier, code):
        result = run_patch(code, args.wheels / "click-8.1.8", parse)
        if "problem" not in result:
            result.update(new_failed=compare(result["new"], official["8.4.1"]["new"]),
                          old_failed=compare(result["old"], official["8.2.0"]["old"]))
        rows.append(dict(id=identifier, **result))

    for parent in json.loads((ROOT / "第一轮父实现清单-12-07.json").read_text()):
        raw = (args.previous / parent["model"] / f"raw-{parent['source_id']:02}.txt").read_text()
        run(f"localized-parent-{parent['source_id']}", add_branch(parse(raw, TARGET)))
    raw4 = (ROOT / "gpt-6-luna/raw-04.txt").read_text()
    raw7 = (ROOT / "gpt-6-luna/raw-07.txt").read_text()
    run("extracted-output-04", extract_code_from_text(raw4))
    run("localized-import-07", fix_local_import(parse(raw7, TARGET)))
    (ROOT / "局部修改与装载对照-12-07.json").write_text(json.dumps(rows, indent=2) + "\n")
    for row in rows:
        print(row["id"], row.get("problem"), row.get("new_failed"), row.get("old_failed"))


if __name__ == "__main__":
    main()
