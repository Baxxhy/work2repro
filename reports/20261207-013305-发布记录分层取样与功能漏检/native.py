"""Replay sampled public library features using isolated installed releases."""
from itertools import product
from importlib import import_module
from importlib.metadata import version
from io import BytesIO, StringIO
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

VERSIONS = {
    "rich": ("14.3.4", "15.0.0"),
    "arrow": ("1.3.0", "1.4.0"),
    "tablib": ("3.7.0", "3.8.0"),
    "babel": ("2.16.0", "2.17.0"),
    "pydantic": ("2.13.0", "2.13.1"),
    "polars": ("1.43.1", "1.43.2"),
}
DOMAINS = {
    "rich": {"tty": [False, True], "newline": [False, True], "flush": [False, True]},
    "arrow": {"start": ["jan", "feb", "leap_feb", "jul"], "distance": ["week", "one_month", "two_months"],
              "future": [False, True], "only_distance": [False, True]},
    "tablib": {"width": ["omitted", "adaptive", "fixed", "default", "invalid"],
               "long_value": [False, True], "freeze": [False, True]},
    "babel": {"file": ["special", "ordinary"], "overlap": [False, True], "broad_first": [False, True],
              "non_ascii": [False, True]},
    "pydantic": {"json": [False, True], "earlier": [False, True], "aliased": [False, True],
                 "uses_previous": [False, True]},
    "polars": {"offset": [0, 3, 6], "length": [2, 4], "reverse": [False, True],
               "aggregation": ["sum", "rows"]},
}
START = {"jan": (2025, 1, 15), "feb": (2025, 2, 15), "leap_feb": (2024, 2, 15), "jul": (2025, 7, 15)}


def domain(task):
    values = DOMAINS[task]
    return [dict(zip(values, inputs, strict=True)) for inputs in product(*values.values())]


def rich(case):
    from rich.console import Console
    from rich.file_proxy import FileProxy

    class Stream(StringIO):
        def isatty(self):
            return case["tty"]

    original = Stream()
    output = StringIO()
    proxy = FileProxy(Console(file=output, color_system=None, force_terminal=False), original)
    proxy.write("plain" + ("\n" if case["newline"] else ""))
    if case["flush"]:
        proxy.flush()
    return {"tty": proxy.isatty(), "printed": output.getvalue()}


def arrow(case):
    import arrow

    left = arrow.get(*START[case["start"]])
    right = (left.shift(days=7) if case["distance"] == "week" else
             left.shift(months=1 if case["distance"] == "one_month" else 2))
    if case["future"]:
        left, right = right, left
    return {"humanized": left.humanize(right, locale="en-us", only_distance=case["only_distance"])}


def tablib(case):
    from openpyxl import load_workbook
    import tablib

    mode = case["width"]
    params = {} if mode == "omitted" else {"column_width": {
        "adaptive": "adaptive", "fixed": 10, "default": None, "invalid": "invalid",
    }[mode]}
    cells = ("abcdefg" if case["long_value"] else "foo", "xy")
    data = tablib.Dataset(cells, headers=["aa", "b"])
    try:
        xlsx = data.export("xlsx", freeze_panes=case["freeze"], **params)
    except (TypeError, ValueError) as error:
        return {"status": type(error).__name__, "widths": None, "frozen": None, "rows": None}
    book = load_workbook(BytesIO(xlsx))
    sheet = book.active
    return {"status": "ok", "widths": [sheet.column_dimensions[column].width for column in ("A", "B")],
            "frozen": sheet.freeze_panes is not None, "rows": [list(row) for row in sheet.values]}


def babel(case):
    from babel.messages.extract import extract_from_dir

    narrow = ("special.py", {"encoding": "utf-8"})
    broad = ("**.py", {"encoding": "latin-1"})
    order = ([broad, narrow] if case["broad_first"] else [narrow, broad]) if case["overlap"] else [narrow]
    expected_text = "café" if case["non_ascii"] else "tea"
    options = []
    with TemporaryDirectory() as tmp:
        filename = case["file"] + ".py"
        (Path(tmp) / filename).write_text(f"_({expected_text!r})\n", encoding="utf-8")
        rows = list(extract_from_dir(tmp, method_map=[("**.py", "python")], options_map=dict(order),
                                     callback=lambda _, __, values: options.append(values.get("encoding"))))
    return {"encoding": options[0], "messages": [row[2] for row in rows]}


def pydantic(case):
    from pydantic import Field, create_model, field_validator

    def check(cls, value, info):
        return value + info.data.get("first", 0) if case["uses_previous"] else value

    fields = [("first", (int, Field(alias="alias") if case["aliased"] else ...)), ("second", (int, ...))]
    if not case["earlier"]:
        fields.reverse()
    validators = {"check_second": field_validator("second")(classmethod(check))}
    model = create_model("Pair", __validators__=validators, **dict(fields))
    payload = {"alias" if case["aliased"] else "first": 11, "second": 7}
    instance = model.model_validate_json(json.dumps(payload)) if case["json"] else model.model_validate(payload)
    return {"first": instance.first, "second": instance.second}


def polars(case):
    import polars as pl

    first, second = list(range(5)), list(range(5, 10))
    if case["reverse"]:
        first, second = second, first
    lazy = pl.concat([pl.LazyFrame({"n": values}) for values in (first, second)])
    query = lazy.slice(case["offset"], case["length"])
    if case["aggregation"] == "sum":
        query = query.select(pl.col("n").sum())
    return {"values": query.collect()["n"].to_list()}


def contract(task, case):
    if task == "rich":
        return {"tty": case["tty"], "printed": "plain\n" if case["newline"] or case["flush"] else ""}
    if task == "arrow":
        phrase = {"week": "a week", "one_month": "a month", "two_months": "2 months"}[case["distance"]]
        return {"humanized": phrase if case["only_distance"] else
                f"in {phrase}" if case["future"] else f"{phrase} ago"}
    if task == "tablib":
        if case["width"] == "invalid":
            return {"status": "ValueError", "widths": None, "frozen": None, "rows": None}
        row = ["abcdefg" if case["long_value"] else "foo", "xy"]
        width = ({"fixed": [10, 10], "default": [13, 13]}.get(case["width"])
                 or [len(row[0]), 2])
        return {"status": "ok", "widths": width, "frozen": case["freeze"], "rows": [["aa", "b"], row]}
    if task == "babel":
        if case["overlap"] and (case["file"] == "ordinary" or case["broad_first"]):
            encoding = "latin-1"
        elif case["file"] == "special":
            encoding = "utf-8"
        else:
            encoding = None
        value = "café" if case["non_ascii"] else "tea"
        if encoding == "latin-1":
            value = value.encode("utf-8").decode("latin-1")
        return {"encoding": encoding, "messages": [value]}
    if task == "pydantic":
        return {"first": 11, "second": 18 if case["earlier"] and case["uses_previous"] else 7}
    if task == "polars":
        source = list(range(5, 10)) + list(range(5)) if case["reverse"] else list(range(10))
        values = source[case["offset"]:case["offset"] + case["length"]]
        return {"values": [sum(values)] if case["aggregation"] == "sum" else values}
    raise ValueError(task)


def observe(root, task, release, cases):
    folder = root / f"{task}-{release}"
    environment = {**os.environ, "PYTHONPATH": str(folder), "PYTHONDONTWRITEBYTECODE": "1",
                   "POLARS_MAX_THREADS": "4"}
    output = subprocess.check_output(
        [sys.executable, __file__, "child", task, release, str(folder)],
        input=json.dumps(cases), env=environment, text=True, timeout=60)
    return json.loads(output)


def normalize(task, output):
    if task == "tablib" and "widths" in output and output["widths"]:
        output = {**output, "widths": [int(x) if int(x) == x else x for x in output["widths"]]}
    return output


def run_child(task, release, source):
    package = import_module(task)
    assert version(task) == release and Path(package.__file__).resolve().is_relative_to(Path(source))
    results = []
    for case in json.load(sys.stdin):
        try:
            results.append(normalize(task, globals()[task](case)))
        except (ValueError, KeyError, AttributeError, TypeError, RuntimeError) as error:
            results.append({"error": type(error).__name__})
    print(json.dumps(results))


def main():
    root = Path(sys.argv[1]).resolve()
    result = {}
    for task, (old, new) in VERSIONS.items():
        cases = domain(task)
        before = observe(root, task, old, cases)
        after = observe(root, task, new, cases)
        result[task] = {"versions": [old, new], "inputs": [
            {"input": case, "authority": contract(task, case), "before": previous, "after": latest}
            for case, previous, latest in zip(cases, before, after, strict=True)]}
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    if len(sys.argv) == 5 and sys.argv[1] == "child":
        run_child(*sys.argv[2:])
    else:
        main()
