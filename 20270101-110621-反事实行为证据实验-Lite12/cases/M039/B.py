from seaborn._core.plot import Plot

target = Plot.share

def build_cases():
    yield {"args": (Plot(),), "kwargs": {}}
    yield {"args": (Plot(),), "kwargs": {"x": False}}
    yield {"args": (Plot(),), "kwargs": {"x": True, "y": False}}
    yield {"args": (Plot(),), "kwargs": {"x": "row", "y": "col"}}
    p = Plot({"x": [1, 2], "g": ["a", "b"]}, x="x").facet(col="g")
    p._shares["x"] = False
    yield {"args": (p,), "kwargs": {"x": "col", "y": True}}

def check_case(case):
    receiver = case["args"][0]
    prior = dict(receiver._shares)
    try:
        result = target(*case["args"], **case["kwargs"])
    except Exception as exc:
        raise AssertionError("share must return a Plot copy for valid sharing specifications") from exc
    if not isinstance(result, Plot):
        raise AssertionError("share must return a Plot")
    if result is receiver:
        raise AssertionError("share must return a copy")
    if receiver._shares != prior:
        raise AssertionError("share must not mutate the receiver")
    expected = dict(prior)
    expected.update(case["kwargs"])
    if result._shares != expected:
        raise AssertionError("copy must contain updated sharing specifications")