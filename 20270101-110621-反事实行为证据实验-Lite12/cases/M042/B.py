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
    for extent in extents:
        yield {"args": (Plot(),), "kwargs": {"extent": extent}}
    yield {"args": (Plot(),), "kwargs": {}}
    for engine in ("tight", "none"):
        yield {"args": (Plot(),), "kwargs": {"engine": engine}}


def check_case(case):
    result = target(*case["args"], **case["kwargs"])
    kwargs = case["kwargs"]
    if "extent" in kwargs:
        extent = kwargs["extent"]
        expected = (extent[0], extent[3], extent[2], extent[1]) if kwargs.get("engine") == "tight" else extent
        if result._layout_spec.get("extent") != expected:
            raise AssertionError("layout must store extent according to the selected engine")
