"""Run fixed, harmless CLI cases against three official Nushell release binaries."""

import argparse
from itertools import product
import json
from pathlib import Path
import re
import subprocess
import sys


VERSIONS = ("0.106.0", "0.107.0", "0.108.0")
MODES = ("default", "big", "little", "native", "invalid")
NUMBERS = (42, 258, 66051, 257)
TYPE_CASES = {
    "compatible_multi_type": 'def stringify []: [int -> int, int -> string] { $in | into string }; 7 | stringify | str length',
    "incompatible_static_type": 'def stringify []: [int -> int, int -> string] { $in | into string }; '
                                'def only_list []: [list<int> -> int] { $in | length }; 7 | stringify | only_list',
    "dynamic_valid": 'let x: record<b: int> = ({b: 1} | to nuon | from nuon); $x.b',
    "dynamic_invalid": 'let x: record<b: int> = ({a: 1} | to nuon | from nuon); $x | describe',
    "combined_valid": 'def stringify []: [int -> int, int -> string] { $in | into string }; '
                      'let x: record<b: int> = (7 | stringify | str length | wrap b | to nuon | from nuon); $x.b',
    "combined_invalid": 'def stringify []: [int -> int, int -> string] { $in | into string }; '
                        'let x: record<b: int> = (7 | stringify | str length | wrap a | to nuon | from nuon); $x | describe',
}


def cli(binary, code, strict=False):
    options = ["--experimental-options=[enforce-runtime-annotations]"] if strict else []
    result = subprocess.run([str(binary), "--no-config-file", "--error-style", "plain", *options, "-c", code],
                            text=True, capture_output=True, check=False, timeout=10)
    match = re.search(r"(?:Error: )?(nu::[\w:]+)", result.stderr)
    return {"exit": result.returncode, "stdout": result.stdout.strip(),
            "error_code": match[1] if match else None, "stderr": result.stderr.strip()}


def expected_endian(version, number, mode):
    if (version != VERSIONS[-1] and mode != "default") or mode == "invalid":
        return None
    order = sys.byteorder if mode == "native" or version == VERSIONS[0] else mode if mode == "little" else "big"
    width = next(width for width in (1, 2, 4, 8) if number.bit_length() < 8 * width)
    return " ".join(f"{byte:08b}" for byte in number.to_bytes(width, order))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("releases", type=Path)
    args = parser.parse_args()
    rows = []
    for version in VERSIONS:
        binary = args.releases / f"nu-{version}-x86_64-unknown-linux-musl/nu"
        assert subprocess.check_output([str(binary), "--version"], text=True).strip() == version
        for number, mode in product(NUMBERS, MODES):
            flag = "" if mode == "default" else " --endian " + mode
            observation = cli(binary, f"{number} | format bits{flag}")
            expected = expected_endian(version, number, mode)
            agrees = (observation["exit"] != 0) if expected is None else (
                observation["exit"] == 0 and observation["stdout"] == expected)
            rows.append({"version": version, "task": "format_bits", "number": number, "mode": mode,
                         "independent_expected": expected, "agrees": agrees, **observation})
        for case, code in TYPE_CASES.items():
            for strict in (False, True):
                rows.append({"version": version, "task": "type_rules", "case": case, "strict": strict,
                             **cli(binary, code, strict)})
    print(json.dumps({"host_byteorder": sys.byteorder, "rows": rows}, indent=2))


if __name__ == "__main__":
    main()
