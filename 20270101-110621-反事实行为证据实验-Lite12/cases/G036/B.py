import sys
sys.path.insert(0, "/testbed")
from seaborn._core.plot import ThemeConfig


target = ThemeConfig._repr_html_


def build_cases():
    yield {"args": (ThemeConfig(),), "kwargs": {}}


def check_case(case):
    obj = case["args"][0] if case["args"] else case["kwargs"].get("self")
    if obj is None:
        raise AssertionError("case must provide a ThemeConfig instance")

    sentinel_rows = ["<tr>sentinel one</tr>", "<tr>sentinel two</tr>"]
    calls = []

    def fake_html_table(value):
        calls.append(value)
        return sentinel_rows

    original = obj._html_table
    try:
        obj._html_table = fake_html_table
        result = target(*case["args"], **case["kwargs"])
    except Exception as exc:
        raise AssertionError("HTML representation must be produced using _html_table") from exc
    finally:
        obj._html_table = original

    if calls != [obj]:
        raise AssertionError("_html_table must be called exactly once with the object")
    if not isinstance(result, str):
        raise AssertionError("HTML representation must be a string")
    if "<div style='height: 300px'>" not in result:
        raise AssertionError("height styling is missing")
    if "<div style='border-style: inset; border-width: 2px'>" not in result:
        raise AssertionError("inset border styling is missing")
    if result.index(sentinel_rows[0]) >= result.index(sentinel_rows[1]):
        raise AssertionError("helper rows must appear in order")
