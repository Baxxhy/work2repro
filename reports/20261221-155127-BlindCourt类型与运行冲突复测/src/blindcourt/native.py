"""Standalone child for disposable offline test containers. Never run on model input on host."""

import ast
import builtins
import contextlib
import json
import os
import sys
import tempfile
import types
from pathlib import Path


def typed_equal(a, b):
    if type(a) is not type(b):
        return False
    if isinstance(a, dict):
        return len(a) == len(b) and all(
            any(typed_equal(k, j) and typed_equal(a[k], b[j]) for j in b) for k in a
        )
    if isinstance(a, (tuple, list)):
        return len(a) == len(b) and all(typed_equal(x, y) for x, y in zip(a, b))
    if type(a).__module__.startswith("pandas."):
        return a.equals(b)
    if type(a).__module__.startswith("numpy"):
        import numpy as np

        return a.dtype == b.dtype and np.array_equal(a, b, equal_nan=True)
    try:
        return bool(a == b)
    except Exception:
        return False


def value(node):
    if isinstance(node, ast.Call) and ast.unparse(node.func) in (
        "pd.DataFrame",
        "pd.Series",
        "np.array",
    ):
        import importlib

        name = ast.unparse(node.func)
        cls = getattr(
            importlib.import_module("numpy" if name == "np.array" else "pandas"),
            name.split(".")[1],
        )
        return cls(
            *(value(a) for a in node.args),
            **{k.arg: value(k.value) for k in node.keywords},
        )
    if isinstance(node, ast.Call) and ast.unparse(node.func) == "SimpleNamespace":
        return types.SimpleNamespace(**{k.arg: value(k.value) for k in node.keywords})
    return ast.literal_eval(node)


def instrument(code, w, trace, interface_only=False):
    symbol = w["target_symbol"].split(":")[-1]
    if w.get("input_binding") is None:
        raise ValueError("missing argument binding")
    expr = ast.parse("_(" + w["input_binding"] + ")", mode="eval").body
    args = tuple(value(a) for a in expr.args)
    kwargs = {k.arg: value(k.value) for k in expr.keywords}
    result = value(ast.parse(w["value_expr"], mode="eval").body)

    def intercept(fn, /, *a, **kw):
        if not typed_equal(args, a) or not typed_equal(kwargs, kw):
            return fn(*a, **kw)
        trace["hits"] = trace.get("hits", 0) + 1
        if w.get("observable") == "exception":
            if result == "NO_RAISE":
                return None
            exc = getattr(builtins, result, None)
            if not isinstance(exc, type) or not issubclass(exc, Exception):
                trace["unsupported"] = True
                raise ValueError("unsupported exception")
            raise exc()
        if w.get("observable", "return") != "return":
            trace["unsupported"] = True
            return fn(*a, **kw)
        return result

    builtins.__bc_inject__ = intercept

    class Calls(ast.NodeTransformer):
        def visit_Call(self, n):
            same = ast.unparse(n.func) == symbol
            self.generic_visit(n)
            if same:
                return ast.copy_location(
                    ast.Call(
                        func=ast.Name(id="__bc_inject__", ctx=ast.Load()),
                        args=[n.func, *n.args],
                        keywords=n.keywords,
                    ),
                    n,
                )
            return n

    tree = ast.parse(code)
    if interface_only and symbol.isidentifier():
        # Replace ONLY an absent entry-point import. All other imports and fixtures remain real.
        def unavailable(*a, **kw):
            trace["unsupported"] = True
            raise RuntimeError("unobserved interface call")

        builtins.__bc_unavailable__ = unavailable
        for i, n in enumerate(tree.body):
            if (
                isinstance(n, ast.ImportFrom)
                and len(n.names) == 1
                and (n.names[0].asname or n.names[0].name) == symbol
            ):
                tree.body[i] = ast.Try(
                    body=[n],
                    handlers=[
                        ast.ExceptHandler(
                            type=ast.Name(id="ModuleNotFoundError", ctx=ast.Load()),
                            name=None,
                            body=ast.parse(symbol + "=__bc_unavailable__").body,
                        )
                    ],
                    orelse=[],
                    finalbody=[],
                )
        ast.fix_missing_locations(tree)
    for n in tree.body:
        if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)):
            for statement in n.body:
                Calls().visit(statement)
    return ast.unparse(tree)


def record_calls(code, symbols, trace):
    """Capture small literal outcomes only, never derive expected output from Base."""

    def record(name, fn, /, *args, **kwargs):
        def event(channel, outcome):
            events = trace.setdefault("events", [])
            if len(events) >= 12:
                return
            try:
                a, b, v = repr(args), repr(kwargs), repr(outcome)
                if len(a) + len(b) + len(v) > 2048:
                    return
                if not all(
                    typed_equal(orig, ast.literal_eval(txt))
                    for orig, txt in [(args, a), (kwargs, b), (outcome, v)]
                ):
                    return
                bindings = ", ".join(
                    [repr(x) for x in args]
                    + [key + "=" + repr(x) for key, x in kwargs.items()]
                )
                events.append(
                    dict(symbol=name, channel=channel, binding=bindings, value=v)
                )
            except Exception:
                return

        try:
            val = fn(*args, **kwargs)
        except Exception as exc:
            event("exception", type(exc).__name__)
            raise
        event("return", val)
        return val

    builtins.__bc_record__ = record

    class Recorder(ast.NodeTransformer):
        def visit_Call(self, n):
            name = ast.unparse(n.func)
            self.generic_visit(n)
            if name in symbols:
                return ast.copy_location(
                    ast.Call(
                        ast.Name("__bc_record__", ast.Load()),
                        [ast.Constant(name), n.func, *n.args],
                        n.keywords,
                    ),
                    n,
                )
            return n

    return ast.unparse(Recorder().visit(ast.parse(code)))


def run(d):
    code = d["code"]
    w = d.get("w")
    trace = {}
    out = {}
    errors = []
    records = {}
    if w:
        code = instrument(code, w, trace, d.get("interface_only", False))
    elif d.get("observe"):
        code = record_calls(code, d["observe"], trace)

    def save(name, status, msg=""):
        if w and (trace.get("hits") != 1 or trace.get("unsupported")):
            status = "unknown"
        out[name] = [status, msg[:340]]
        if trace.get("events"):
            records[name] = trace["events"]

    if d.get("sg"):
        with tempfile.TemporaryDirectory() as tmp:
            f = Path(tmp) / "certificate.py"
            f.write_text(code)
            mod = types.ModuleType("certificate")
            mod.__file__ = str(f)
            sys.modules["certificate"] = mod
            exec(compile(code, str(f), "exec"), mod.__dict__)
            if not callable(mod.target):
                raise ValueError("missing target")
            for i, case in enumerate(mod.build_cases()):
                if i >= 500 or set(case) != {"args", "kwargs"}:
                    raise ValueError("invalid factory cases")
                trace.clear()
                try:
                    mod.check_case(case)
                except AssertionError as e:
                    save(str(i), "reject", str(e))
                except BaseException as e:
                    save(str(i), "error", type(e).__name__)
                else:
                    save(str(i), "pass")
    else:
        import pytest

        class Monitor:
            def pytest_runtest_makereport(self, item, call):
                if call.when == "call" and call.excinfo:
                    exc = call.excinfo.value
                    trace["assertion"] = isinstance(exc, AssertionError) or (
                        isinstance(exc, pytest.fail.Exception)
                        and "DID NOT RAISE" in str(exc)
                    )

            def pytest_runtest_setup(self, item):
                trace.clear()

            def pytest_collectreport(self, report):
                if report.failed:
                    errors.append(str(report.longrepr)[-300:])

            def pytest_runtest_logreport(self, report):
                name = report.nodeid.partition("::")[2] or report.nodeid
                if report.failed:
                    msg = str(report.longrepr).strip().splitlines()[-1]
                    check = trace.get("assertion", False)
                    save(
                        name,
                        ("reject" if check else "fail")
                        if report.when == "call"
                        else "error",
                        msg,
                    )
                elif report.skipped:
                    save(name, "skip")
                elif report.when == "call":
                    save(name, "pass")

        with tempfile.TemporaryDirectory() as td:
            folder = Path(td)
            for src in Path.cwd().iterdir():
                if not src.name.startswith(".") and src.name != "test_generated.py":
                    (folder / src.name).symlink_to(src)
            test = folder / "test_generated.py"
            test.write_text(code)
            rc = pytest.main(
                [
                    "-q",
                    "--tb=short",
                    "-c",
                    "/dev/null",
                    "-p",
                    "no:cacheprovider",
                    str(test),
                ],
                plugins=[Monitor()],
            )
            if rc > 1:
                errors.append("pytest_exit_" + str(rc))
    return dict(items=out, collection=errors[:3], observations=records)


if __name__ == "__main__":
    sys.path[:0] = [os.getcwd() + "/src", os.getcwd(), os.getcwd() + "/lib"]
    with (
        open(os.devnull, "w") as dev,
        contextlib.redirect_stdout(dev),
        contextlib.redirect_stderr(dev),
    ):
        try:
            payload = run(json.load(sys.stdin))
        except BaseException as e:
            payload = {
                "items": {},
                "collection": [type(e).__name__ + ": " + str(e)[:240]],
            }
    print(json.dumps(payload))
