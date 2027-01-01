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
    receiver = case["args"][0] if case["args"] else None
    prior = dict(receiver._shares) if isinstance(receiver, Plot) else None
    try:
        result = target(*case["args"], **case["kwargs"])
    except Exception as exc:
        raise AssertionError("share must return a Plot copy for valid sharing specifications") from exc
    assert isinstance(result, Plot)
    assert result is not receiver
    if prior is not None:
        assert receiver._shares == prior
        if hasattr(receiver, "_data") and hasattr(result, "_data"):
            assert result._data is receiver._data
        if hasattr(receiver, "_facet_spec") and hasattr(result, "_facet_spec"):
            assert result._facet_spec == receiver._facet_spec
        expected = dict(prior)
        expected.update(case["kwargs"])
        assert result._shares == expected
