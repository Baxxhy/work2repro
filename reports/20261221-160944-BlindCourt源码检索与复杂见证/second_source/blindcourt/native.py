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


class AttrProxy(dict):
    """A field record, not a replacement for methods or type identity."""

    def __getattr__(self, key):
        if key.startswith("_") or key not in self:
            raise AttributeError(key)
        return self[key]


class RaiseWitness(str):
    pass


class TypeRef(str):
    pass


def sources(request):
    """Read only Python source within this disposable project checkout."""
    import re

    root = Path.cwd().resolve()
    hints = request.get("errors", "")[:3000]
    names = set(re.findall(r"['\x60]([a-zA-Z_]\w*)['\x60]", hints))
    names.update(re.findall(r"\b[A-Za-z]+Config\b", hints))
    if any(x.lower().endswith("config") for x in names):
        names.add("Config")
    entries = request.get("entries", [])[:15]
    wanted = {x.rsplit(":", 1)[-1].split(".")[-1] for x in entries}
    files = {}
    for e in entries:
        rel = e.split(":")[0].removeprefix("/testbed/").removeprefix("/root/my_repo/")
        file = (root / rel).resolve()
        if root in file.parents and file.suffix == ".py" and file.is_file():
            files[file] = True
    for rel, number in request.get("frames", [])[:12]:
        f = (root / rel).resolve()
        if root in f.parents and f.suffix == ".py" and f.is_file():
            files[f] = True
    cap = 50
    output = []

    def take(file, lines, idx):
        if not 0 <= idx < len(lines) or len(output) >= cap:
            return
        record = [str(file.relative_to(root)), idx + 1, lines[idx][:220]]
        if record not in output:
            output.append(record)

    for file in list(files)[:4]:
        if file.stat().st_size > 2000000:
            continue
        text = file.read_text(errors="replace")
        lines = text.splitlines()
        try:
            tree = ast.parse(text)
        except SyntaxError:
            continue
        points = [
            num - 1
            for rel, num in request.get("frames", [])
            if rel == str(file.relative_to(root))
        ]
        for node in ast.walk(tree):
            if isinstance(node, ast.ClassDef) and node.name in names:
                points.insert(0, node.lineno - 1)
        for i, line in enumerate(lines):
            if any(re.search(r"\b" + re.escape(x) + r"\b", line) for x in names):
                if "import " in line or "(" in line or "." in line:
                    points.append(i)
        imports = [n for n in tree.body if isinstance(n, (ast.Import, ast.ImportFrom))]
        for n in imports:
            if any(x in lines[n.lineno - 1] for x in names) or n in imports[:5]:
                take(file, lines, n.lineno - 1)
        focus = [
            n.lineno - 1
            for n in ast.walk(tree)
            if isinstance(n, ast.FunctionDef) and n.name in wanted
        ]
        for i in dict.fromkeys(points[:4] + focus[:2]):
            for j in range(i - 2, i + 9):
                take(file, lines, j)
        if points:
            for j in range(points[0] - 5, points[0] + 23):
                take(file, lines, j)
    # Prefer existing fixture and example call sites over distant unrelated lines.
    for folder in [root / "tests", *(f.parent / "tests" for f in files)]:
        if not folder.is_dir() or root not in folder.resolve().parents:
            continue
        for index, f in enumerate(sorted(folder.rglob("*.py"))):
            if index >= 350 or len(output) >= cap:
                break
            if root not in f.resolve().parents or f.stat().st_size > 300000:
                continue
            lines = f.read_text(errors="replace").splitlines()
            for i, line in enumerate(lines):
                if any(x + "(" in line for x in wanted | names):
                    for j in range(i - 3, i + 6):
                        take(f, lines, j)
                    break
    return {"lines": sorted(output)}


def typed_equal(a, b):
    if isinstance(a, TypeRef):
        return isinstance(b, type) and b.__qualname__ == str(a)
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
    if (
        isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id in {"AttrProxy", "RaiseWitness", "TypeRef"}
    ):
        if node.keywords or len(node.args) != 1:
            raise ValueError("expected a single literal")
        arg = ast.literal_eval(node.args[0])
        if node.func.id == "AttrProxy":
            if type(arg) != dict:
                raise ValueError("expected fields")

            def wrap(v):
                if isinstance(v, dict):
                    return AttrProxy({k: wrap(x) for k, x in v.items()})
                if isinstance(v, list):
                    return [wrap(x) for x in v]
                return v

            return wrap(arg)
        if type(arg) != str:
            raise ValueError("expected a name")
        return (RaiseWitness if node.func.id == "RaiseWitness" else TypeRef)(arg)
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
        if w.get("observable") == "exception" or isinstance(result, RaiseWitness):
            if result == "NO_RAISE":
                return None
            module, _, leaf = result.rpartition(".")
            exc = getattr(sys.modules.get(module) if module else builtins, leaf, None)
            if not exc and not module:
                exc = getattr(fn, "__globals__", {}).get(leaf)
            if not isinstance(exc, type) or not issubclass(exc, Exception):
                trace["unsupported"] = True
                raise ValueError("unsupported exception")
            try:
                raised = exc()
            except TypeError:
                try:
                    raised = exc("injected")
                except Exception:
                    trace["unsupported"] = True
                    raise
            trace["raised"] = raised
            raise raised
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
        try:

            def serialize(x):
                if isinstance(x, type):
                    return "TypeRef(" + repr(x.__qualname__) + ")"
                raw = repr(x)
                if len(raw) > 1100 or not typed_equal(x, ast.literal_eval(raw)):
                    raise ValueError()
                return raw

            binding = ", ".join(
                [serialize(x) for x in args]
                + [k + "=" + serialize(v) for k, v in kwargs.items()]
            )
            if len(binding) < 1500:
                trace.setdefault("inputs", []).append([name, binding])
        except Exception:
            pass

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
    if "source_request" in d:
        return sources(d["source_request"])
    code = d["code"]
    w = d.get("w")
    trace = {}
    out = {}
    errors = []
    records = {}
    inputs = []
    frames = []
    if w:
        code = instrument(code, w, trace, d.get("interface_only", False))
    elif d.get("observe"):
        code = record_calls(code, d["observe"], trace)

    def save(name, status, msg=""):
        if w and (trace.get("hits") != 1 or trace.get("unsupported")):
            status = "unknown"
        for pair in trace.get("inputs", [])[:5]:
            if pair not in inputs and len(inputs) < 50:
                inputs.append(pair)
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
                    check = e is trace.get("raised") or (
                        "DID NOT RAISE" in str(e) and w
                    )
                    save(
                        str(i),
                        "reject" if check else "error",
                        type(e).__name__ + ": " + str(e)[:170],
                    )
                else:
                    save(str(i), "pass")
    else:
        import pytest

        class Monitor:
            def pytest_runtest_makereport(self, item, call):
                if call.when == "call" and call.excinfo:
                    exc = call.excinfo.value
                    for frame in call.excinfo.traceback:
                        f = Path(str(frame.path)).resolve()
                        if (
                            Path.cwd() in f.parents
                            and f.suffix == ".py"
                            and len(frames) < 30
                        ):
                            pair = [str(f.relative_to(Path.cwd())), frame.lineno + 1]
                            if pair not in frames:
                                frames.append(pair)
                    trace["assertion"] = (
                        exc is trace.get("raised")
                        or isinstance(exc, AssertionError)
                        or (
                            isinstance(exc, pytest.fail.Exception)
                            and "DID NOT RAISE" in str(exc)
                        )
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
    return dict(
        items=out,
        collection=errors[:3],
        observations=records,
        inputs=inputs,
        frames=frames,
    )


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
