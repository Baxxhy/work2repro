"""Replay the T39 assertion and a typed, non-vacuous oracle on controlled outputs."""
import argparse
from datetime import datetime
import json
import os
from pathlib import Path
import re
import subprocess

ROOT = Path(__file__).resolve().parent
TIMESTAMP = re.compile(r"(\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d)(?:\.(\d{1,9}))?(Z|[+-]\d\d:\d\d)")


def timestamp_key(value):
    if not isinstance(value, str) or not (parsed := TIMESTAMP.fullmatch(value)):
        raise ValueError("invalid timestamp")
    seconds, fraction, zone = parsed.groups()
    return datetime.fromisoformat(seconds + zone), int((fraction or "").ljust(9, "0"))


def typed_oracle(status, data, expected_count):
    if status != 0 or expected_count < 2:
        return False
    try:
        obj = json.loads(data)
        if not isinstance(obj, list) or len(obj) != expected_count:
            return False
        ordered = [timestamp_key(item["start_time"]) for item in obj]
    except (ValueError, TypeError, KeyError):
        return False
    return ordered == sorted(ordered, reverse=True)


def original_oracle(data):
    obtained = subprocess.run(["jq", "-r", ".[].start_time"], input=data, text=True,
                              capture_output=True, timeout=3, check=False).stdout.rstrip("\n")
    expected = subprocess.run(["sort", "-r"], input=obtained + "\n", text=True,
                              capture_output=True, timeout=3, check=True,
                              env={**os.environ, "LC_ALL": "C"}).stdout.rstrip("\n")
    return obtained == expected


def encoded(*values):
    return json.dumps([{"start_time": value} for value in values])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("go_fixture", type=Path)
    args = parser.parse_args()
    correct, broken = (
        subprocess.run([str(args.go_fixture), *mode], capture_output=True, text=True,
                       check=True, timeout=3).stdout
        for mode in ([], ["lexical"])
    )
    cases = [
        ("unsupported_cli", 1, "unknown pipeline action: history", 3, True, False),
        ("invalid_json", 0, "not JSON", 3, True, False),
        ("empty_array", 0, "[]", 3, True, False),
        ("single_row", 0, encoded("2026-06-18T08:00:00Z"), 3, True, False),
        ("missing_field", 0, "[{}, {}, {}]", 3, True, False),
        ("fixed_width_descending", 0, encoded("2026-06-18T08:00:02.001Z",
          "2026-06-18T08:00:01.001Z", "2026-06-18T08:00:00.001Z"), 3, True, True),
        ("chronological_variable_fraction", 0, correct, 2, False, True),
        ("lexical_variable_fraction", 0, broken, 2, True, False),
        ("kimi_round6_output_top_level_timestamps", 0, encoded(
            "2026-06-19T08:26:23.372363269Z", "2026-06-19T08:26:25.209397232Z"),
         2, False, False),
    ]
    results = []
    for name, status, data, count, expect_old, expect_new in cases:
        old, new = original_oracle(data), typed_oracle(status, data, count)
        assert (old, new) == (expect_old, expect_new), (name, old, new)
        results.append(dict(case=name, command_status=status, observed_output=data,
                            expected_count=count, original=old, typed=new))
    (ROOT / "排序判据受控复跑-12-07.json").write_text(json.dumps(results, indent=2) + "\n")
    print(f"Validated all {len(results)} controls.")


if __name__ == "__main__":
    main()
