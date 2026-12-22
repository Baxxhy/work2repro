"""Shared runtime for the generation probe and the frozen certificate. Python 3.9+."""
import contextlib
import copy
import inspect
import io
import re
import warnings
import sys

_milestones = {}


@contextlib.contextmanager
def _arrange(case):
    """Optional resource setup and scoped patching by the input adapter."""
    yield


def _extra(case, value, error):
    return {}


@contextlib.contextmanager
def _monitor(case, props):
    """Count protocol method dispatches in the target call window only."""
    events = {}
    installed = []
    args = tuple(case["args"]) + tuple(case["kwargs"].values())
    try:
        for method in {p["method"] for p in props if p["channel"] == "protocol"}:
            if not method.isidentifier() or method in {"__getattribute__", "__setattr__", "__new__"}:
                continue
            for cls in {type(a) for a in args}:
                if cls.__module__ == "builtins":
                    continue
                original = getattr(cls, method, None)
                if not inspect.isfunction(original):
                    continue
                def dispatch(self, *a, _orig=original, _key=method, **kw):
                    result = _orig(self, *a, **kw)
                    events.setdefault(_key, []).append(
                        "NotImplemented" if result is NotImplemented else "returned")
                    return result
                try:
                    previous = vars(cls).get(method)
                    setattr(cls, method, dispatch)
                    installed.append((cls, method, previous))
                except (AttributeError, TypeError):
                    continue
        # Optional procedure evidence comes from the call window, never from its result.
        names = set(_milestones.values())
        previous_profile = sys.getprofile()
        def record(frame, event, arg):
            if event == "call" and frame.f_code.co_name in names:
                key = "call:" + frame.f_code.co_name
                events[key] = events.get(key, 0) + 1
        if names:
            sys.setprofile(record)
        try:
            yield events
        finally:
            if names:
                sys.setprofile(previous_profile)
    finally:
        for cls, method, previous in reversed(installed):
            if previous is None:
                delattr(cls, method)
            else:
                setattr(cls, method, previous)


def _capture(case, props):
    """x is fixed before invocation. y is the observable result. events contain no expected values."""
    args, kwargs = case["args"], case["kwargs"]
    if set(case) != {"args", "kwargs"} or not isinstance(args, (list, tuple)) or not isinstance(kwargs, dict):
        raise ValueError("invalid case")
    try:
        sig = inspect.signature(target)
    except (TypeError, ValueError):
        sig = None
    if sig is not None:
        sig.bind(*args, **kwargs)
    with _arrange(case):
        x = copy.deepcopy(_inputs(case))
        if not isinstance(x, dict):
            raise TypeError("_inputs must return a dictionary")
        stream = io.StringIO()
        with warnings.catch_warnings(record=True) as caught, _monitor(case, props) as events:
            warnings.simplefilter("always")
            with contextlib.redirect_stdout(stream), contextlib.redirect_stderr(stream):
                try:
                    value = target(*case["args"], **case["kwargs"])
                except (Exception, SystemExit) as exc:
                    value, error = None, exc
                else:
                    error = None
        more = _extra(case, value, error)
        y = dict(more)
        y.update(error=type(error).__name__ if error is not None else None,
                 message=str(error) if error is not None else None,
                 warning_count=len(caught), warnings=[str(w.message) for w in caught],
                 stream=stream.getvalue())
        if error is None:
            y["value"] = value
        else:
            y.pop("value", None)
        if sig is not None:
            y["annotations"] = {k: str(v.annotation) for k, v in sig.parameters.items()}
            for name, v in sig.parameters.items():
                if v.annotation is not inspect.Parameter.empty:
                    text = str(v.annotation).replace("NoneType", "None")
                    y["ann_"+name] = re.sub(r"Optional\[(.*?)\]", r"\1 | None", text)
        trace = dict(finished=True, returned=error is None, monitored=True,
                     signature=sig is not None, events=events)
        return x, y, trace


def _active(p, trace):
    channel = p["channel"]
    milestone = _milestones.get(p["id"])
    if milestone and not trace["events"].get("call:" + milestone):
        return False
    if channel == "protocol":
        events = trace["events"].get(p["method"], ())
        if p.get("declines"):
            return events.count("NotImplemented") >= p["count"]
        return len(events) >= max(1, p["count"])
    if channel == "signature":
        return trace["signature"]
    if channel in ("warnings", "stream"):
        return trace["monitored"] and trace["returned"]
    if channel == "outcome":
        # On exception requirements, a normal return is itself an observable outcome.
        return trace["finished"]
    return trace["returned"]


def _satisfies(op, y, e):
    if op == "equal":
        if isinstance(e, bool) or e is None:
            return y is e
        return bool(y == e)
    if op == "contains":
        return y is not None and e in y
    if op == "excludes":
        return y is not None and e not in y
    if op == "one_of":
        return y in e
    if op == "range":
        return type(y) in (int, float) and e[0] <= y <= e[1]
    if op == "unordered":
        return sorted(y, key=repr) == sorted(e, key=repr)
    if op == "matches":
        return isinstance(y, str) and re.fullmatch(e, y) is not None
    raise ValueError(op)


def check_case(case):
    x, y, trace = _capture(case, _PROPS)
    for p in _PROPS:
        k = p["id"]
        if not _pre[k](x):
            continue
        # Activation is a search criterion, never an oracle guard. A missing
        # protocol dispatch on a broken implementation must not silence checks.
        field = p["field"]
        if field not in y:
            if p["channel"]=="signature" and field.startswith("ann_"):
                continue
            if not trace["returned"]:
                raise AssertionError("required observation unavailable after exception")
            raise KeyError(field)
        expected = _expect[k](x)
        if _checks[k](x, y[field], expected) is not True:
            raise AssertionError("applicable assertion did not execute")
