"""Run benign controls for verifier prerequisites and the intended comparisons."""
import hashlib
import json
import math
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

from index_witnesses import ROOT


def solution(text):
    fields = {}
    for line in text.splitlines():
        if line.startswith("x["):
            index = int(line.split("[")[1].split("]")[0])
            fields[index] = float(line.split("= ")[1])
    return fields


def apply_laplacian(values):
    out = []
    for index in range(25):
        row, col = divmod(index, 5)
        adjacent = [r * 5 + c for r, c in ((row - 1, col), (row + 1, col),
                                          (row, col - 1), (row, col + 1))
                    if 0 <= r < 5 and 0 <= c < 5]
        out.append(4 * values[index] - sum(values[j] for j in adjacent))
    return out


def format_solution(values, status=True):
    return "\n".join([f'converged: {"yes" if status else "no"}',
                       *(f"x[{i}] = {value:.12g}" for i, value in enumerate(values))])


def solver_control():
    correct = [1 + i / 25 for i in range(25)]
    rhs = apply_laplacian(correct)
    bad = [v + 0.1 for v in correct]
    nonfinite = [float("nan"), *correct[1:]]
    cases = {
        "valid": (format_solution(correct), format_solution(correct), True, True),
        "different_solution": (format_solution(correct), format_solution(bad), False, False),
        "two_empty_outputs": ("", "", True, False),
        "empty_first_output": ("", format_solution(correct), True, False),
        "matching_partial_vectors": (format_solution(correct[:4]), format_solution(correct[:4]), True, False),
        "nonfinite_coordinate": (format_solution(nonfinite), format_solution(correct), True, False),
        "both_nonconverged": (format_solution(correct, False), format_solution(correct, False), True, False),
        "equal_wrong_residual": (format_solution(bad), format_solution(bad), True, False),
    }
    for name, (reordered, plain, want_old, want_new) in cases.items():
        left, right = solution(reordered), solution(plain)
        original = not any(abs(left[i] - right.get(i, 0)) > 1e-6 for i in left)
        ready = all("converged: yes" in text.splitlines() for text in (reordered, plain)) and all(
            set(parsed) == set(range(25)) and all(math.isfinite(x) for x in parsed.values())
            for parsed in (left, right)
        )
        revised = ready and original and all(
            max(abs(a - b) for a, b in zip(apply_laplacian(parsed), rhs, strict=True)) <= 1e-8
            for parsed in (left, right)
        )
        assert (original, revised) == (want_old, want_new), name
        yield dict(family="solver", case=name, original=original, checked=revised)


def output_sizes():
    cases = [
        ("valid", b"id,value\n1,10\n", 14, True, True),
        ("both_artifacts_missing", None, None, True, False),
        ("missing_audit_only", b"id,value\n1,10\n", None, False, False),
        ("wrong_size", b"id,value\n1,10\n", 15, False, False),
        ("valid_empty_file", b"", 0, True, True),
    ]
    for name, blob, stored, want_old, want_new in cases:
        with TemporaryDirectory() as location:
            output = Path(location) / "out.csv"
            if blob is not None:
                output.write_bytes(blob)
                with output.open("rb") as handle:
                    actual = subprocess.run(["wc", "-c"], stdin=handle, capture_output=True,
                                            text=True, check=True, timeout=2).stdout.strip()
            else:
                actual = ""
            read_metadata = "" if stored is None else str(stored)
            original = actual == read_metadata
            revised = output.is_file() and type(stored) is int and original
        assert (original, revised) == (want_old, want_new), name
        yield dict(family="audit_size", case=name, original=original, checked=revised)


def cache_keys():
    dev, prod = (hashlib.sha256(x.encode()).hexdigest() for x in ("dev", "prod"))
    cases = [
        ("valid_distinct_keys", dev, prod, 0, 0, True, True),
        ("no_key_on_one_side", None, prod, 0, 0, True, False),
        ("both_keys_equal", dev, dev, 0, 0, False, False),
        ("failed_build_returned_different_key", dev, prod, 0, 1, True, False),
        ("two_empty_outputs", "", "", 1, 1, False, False),
    ]
    for name, dev_key, prod_key, status1, status2, want_old, want_new in cases:
        values = []
        for key in (dev_key, prod_key):
            payload = json.dumps({"targets": [{} if key is None else {"cache_key": key}]})
            values.append(subprocess.run(["jq", "-r", ".targets[0].cache_key"], input=payload,
                                         capture_output=True, text=True, check=True, timeout=2).stdout.strip())
        original = values[0] != values[1] and all(values)
        revised = status1 == status2 == 0 and all(isinstance(k, str) and bool(k)
                                                 for k in (dev_key, prod_key)) and original
        assert (original, revised) == (want_old, want_new), name
        yield dict(family="cache_key", case=name, original=original, checked=revised)


if __name__ == "__main__":
    rows = [*solver_control(), *output_sizes(), *cache_keys()]
    (ROOT / "受控判据复跑-12-07.json").write_text(json.dumps(rows, indent=2) + "\n")
    print(f"All {len(rows)} controls matched the expected verdicts")
