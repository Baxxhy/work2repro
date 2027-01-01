from seaborn._core.plot import Plot


target = Plot.layout


def build_cases():
    extents = [
        (0.1, 0.2, 0.9, 0.8),
        (0.0, 0.0, 1.0, 1.0),
        (0.15, 0.25, 0.75, 0.85),
    ]
    for engine in (None, "none", "constrained", "tight"):
        for extent in extents:
            yield {"args": (Plot(),), "kwargs": {"engine": engine, "extent": extent}}
    yield {"args": (Plot(),), "kwargs": {"extent": extents[0]}}
    yield {"args": (Plot(),), "kwargs": {}}
    for engine in ("tight", "none"):
        yield {"args": (Plot(),), "kwargs": {"engine": engine}}


def check_case(case):
    try:
        result = target(*case["args"], **case["kwargs"])
    except Exception as exc:
        raise AssertionError("layout must accept a valid extent and engine") from exc
    if "extent" in case["kwargs"]:
        extent = case["kwargs"]["extent"]
        engine = case["kwargs"].get("engine")
        expected = (extent[0], extent[3], extent[2], extent[1]) if engine == "tight" else extent
        assert result._layout_spec.get("extent") == expected
