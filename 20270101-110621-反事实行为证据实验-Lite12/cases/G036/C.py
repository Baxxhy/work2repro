import sys
sys.path.insert(0, "/testbed")
from seaborn._core.plot import ThemeConfig

target = ThemeConfig._repr_html_

def build_cases():
    yield {"args": (ThemeConfig(),), "kwargs": {}}

def check_case(case):
    obj = case["args"][0] if case["args"] else case["kwargs"].get("self")
    try:
        result = target(*case["args"], **case["kwargs"])
    except Exception as exc:
        raise AssertionError("HTML representation must be produced") from exc
    assert isinstance(result, str)
    assert "<div style='height: 300px'>" in result
    assert "<div style='border-style: inset; border-width: 2px'>" in result
    assert result.startswith("<div style='height: 300px'>")
    assert result.rstrip().endswith("</div>")
    assert "<table>" in result and "</table>" in result
    assert obj is not None
    for k, v in obj.items():
        row = f"<tr><td>{k}:</td><td style='text-align:left'>{v!r}</td></tr>"
        assert row in result

