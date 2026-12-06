"""Replay the first selected Polars issue with a reproducible result-level delta."""
from importlib.metadata import version
from itertools import product
import json
import os
from pathlib import Path
import subprocess
import sys

VERSIONS = ("1.43.0", "1.43.1")
FIELDS = {"duplicates": [False, True], "left_first": [False, True],
          "keep_keys": ["all", "first_two"], "offset": [0, 1, 2], "length": [1, 2]}
VALUES = {
    False: [(1, "A"), (0, "B"), (2, "C")],
    True: [(1, "A"), (0, "B"), (2, "C"), (0, "D"), (1, "E")],
}
RIGHT = [(0, 9), (1, 8), (2, 7)]


def observe(cases):
    import polars as pl
    rows = []
    for case in cases:
        left = pl.LazyFrame(VALUES[case["duplicates"]], schema=["key", "label"], orient="row")
        right = pl.LazyFrame(RIGHT, schema=["key", "rank"], orient="row")
        query = left.join(right, on="key", maintain_order="left_right" if case["left_first"] else "right_left")
        if case["keep_keys"] == "first_two":
            query = query.filter(pl.col("key") < 2)
        output = query.slice(case["offset"], case["length"]).collect()
        rows.append({"rows": [list(row) for row in output.iter_rows()]})
    return rows


def expected(case):
    left = VALUES[case["duplicates"]]
    if not case["left_first"]:
        left = sorted(left, key=lambda record: record[0])
    ranks = dict(RIGHT)
    rows = [[key, label, ranks[key]] for key, label in left if case["keep_keys"] == "all" or key < 2]
    return {"rows": rows[case["offset"]:case["offset"] + case["length"]]}


def main(root):
    cases = [dict(zip(FIELDS, values, strict=True)) for values in product(*FIELDS.values())]
    outputs = []
    for release in VERSIONS:
        folder = root / f"polars-{release}"
        env = {**os.environ, "PYTHONPATH": str(folder), "POLARS_MAX_THREADS": "2", "PYTHONDONTWRITEBYTECODE": "1"}
        retired = subprocess.check_output([sys.executable, __file__, "child", release, str(folder)],
                                          env=env, text=True, input=json.dumps(cases), timeout=55)
        outputs.append(json.loads(retired))
    records = [{"input": case, "authority": expected(case), "before": old, "after": new}
               for case, old, new in zip(cases, *outputs, strict=True)]
    print(json.dumps({"versions": VERSIONS, "inputs": records}, indent=2))


if __name__ == "__main__":
    if len(sys.argv) == 4 and sys.argv[1] == "child":
        import polars
        assert version("polars") == sys.argv[2]
        assert Path(polars.__file__).resolve().is_relative_to(Path(sys.argv[3]))
        print(json.dumps(observe(json.load(sys.stdin))))
    else:
        main(Path(sys.argv[1]).resolve())
