"""Observe two-pass Ruff idempotence on fixed ordinary Python examples."""
import argparse
import ast
from collections import defaultdict
import json
from pathlib import Path
import subprocess

from fetch_ruff import VERSIONS

ROOT = Path(__file__).resolve().parent
INPUTS = {
    "upstream_shape": 'print(f"{ {}, 1, }")\n',
    "scalar_tuple": 'print(f"{ 2, 3, }")\n',
    "longer_tuple": 'print(f"items: { 2, 3, 4, }!")\n',
    "nested_call": 'print(len(f"{ 2, 3, }"))\n',
    "without_trailing_comma": 'print(f"{ 2, 3 }")\n',
    "plain_tuple_control": 'print((2, 3,))\n',
    "simple_control": 'print(f"{ 2 + 3 }")\n',
}


def format_text(exe, text):
    args = [str(exe), "format", "--isolated", "--line-length", "88",
            "--stdin-filename", "probe.py", "-"]
    out = subprocess.run(args, input=text, text=True, capture_output=True, timeout=4)
    return dict(exit=out.returncode, stdout=out.stdout, stderr=out.stderr)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("executables", type=Path)
    args = parser.parse_args()
    rows = []
    for version in VERSIONS:
        exe = args.executables / version / "ruff"
        reported = subprocess.check_output([exe, "--version"], text=True).strip()
        assert reported.split()[:2] == ["ruff", version]
        for case, text in INPUTS.items():
            ast.parse(text)
            for repeat in (1, 2):
                a = format_text(exe, text)
                b = format_text(exe, a["stdout"])
                rows.append(dict(version=version, case=case, input=text, repeat=repeat, first=a, second=b))
    batches = defaultdict(list)
    for row in rows:
        batches[(row["version"], row["case"])].append((row["first"], row["second"]))
    assert all(first == second for first, second in batches.values())
    (ROOT / "Ruff两次格式化原始观察-12-07.json").write_text(json.dumps(rows, indent=2) + "\n")


if __name__ == "__main__":
    main()
