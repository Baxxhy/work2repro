"""Design Point 2: Causal Contrastive Auditor & Executable Witness Sandbox.

Instead of translating arbitrary Python assertions into Z3 (which dropped 74.7%
of real assertions in prior experiments), BlindCourt executes the REAL Python
assertion logic against certified counterfactual outputs y+ (compliant DOF
variants) and y- (deceptive violating outputs) in an isolated subprocess.
"""

from __future__ import annotations

import ast
import json
import re
import subprocess
import sys
import textwrap
from typing import List, Optional, Set, Tuple

from .models import (
    BlindSpecInput,
    CausalAuditFinding,
    ClauseVerdict,
    EpistemicPartition,
    WitnessCase,
)


def _call_name(node: ast.Call) -> str:
    """Return dotted or leaf name of an AST Call node."""
    func = node.func
    if isinstance(func, ast.Name):
        return func.id
    if isinstance(func, ast.Attribute):
        parts = [func.attr]
        cur = func.value
        while isinstance(cur, ast.Attribute):
            parts.append(cur.attr)
            cur = cur.value
        if isinstance(cur, ast.Name):
            parts.append(cur.id)
        return ".".join(reversed(parts))
    return ""


def _leaf_name(symbol: str) -> str:
    return symbol.split(":")[-1].split(".")[-1].strip()


class CausalContrastAuditor:
    """AST auditor enforcing causal contrastive test properties."""

    def audit(
        self,
        spec: BlindSpecInput,
        partition: EpistemicPartition,
        test_code: str,
    ) -> List[CausalAuditFinding]:
        findings: List[CausalAuditFinding] = []
        try:
            tree = ast.parse(test_code)
        except SyntaxError as exc:
            findings.append(
                CausalAuditFinding(
                    kind="syntax_error",
                    test_name="<module>",
                    detail=f"Candidate test failed syntax parse: {exc}",
                    severity="error",
                )
            )
            return findings

        test_funcs = [
            n
            for n in tree.body
            if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))
            and (n.name.startswith("test_") or n.name in {"build_cases", "check_case"})
        ]
        target_leaves = {_leaf_name(ep) for ep in spec.entry_points if ep.strip()}
        doc_lower = (spec.requirement + "\n" + spec.public_docs).lower()

        # 1. Suite-wide Default-Unmasking & Switch-Contrast checks
        all_calls: List[Tuple[str, ast.Call]] = []
        for fn in test_funcs:
            for node in ast.walk(fn):
                if isinstance(node, ast.Call):
                    all_calls.append((fn.name, node))

        for clause in partition.must_hold:
            if clause.optional_default_arg:
                arg = clause.optional_default_arg
                pairs = {}
                for _, c in all_calls:
                    if target_leaves and _leaf_name(_call_name(c)) not in target_leaves:
                        continue
                    if any(k.arg is None for k in c.keywords):
                        continue
                    key = (
                        _call_name(c),
                        tuple(ast.dump(a) for a in c.args),
                        tuple(
                            sorted(
                                (k.arg, ast.dump(k.value))
                                for k in c.keywords
                                if k.arg != arg
                            )
                        ),
                    )
                    pairs.setdefault(key, set()).add(
                        any(k.arg == arg for k in c.keywords)
                    )
                if {True, False} not in pairs.values():
                    findings.append(
                        CausalAuditFinding(
                            kind="default_masking",
                            test_name="<suite>",
                            detail=f"Clause {clause.clause_id} requires omitted and explicit '{arg}' for the same input.",
                            severity="error",
                        )
                    )

            if clause.toggle_arg:
                targ = clause.toggle_arg
                pairs = {}
                seen_bools: Set[bool] = set()
                for _, c in all_calls:
                    if target_leaves and _leaf_name(_call_name(c)) not in target_leaves:
                        continue
                    for kw in c.keywords:
                        if (
                            kw.arg == targ
                            and isinstance(kw.value, ast.Constant)
                            and isinstance(kw.value.value, bool)
                        ):
                            seen_bools.add(kw.value.value)
                            key = (
                                _call_name(c),
                                tuple(ast.dump(a) for a in c.args),
                                tuple(
                                    sorted(
                                        (k.arg or "", ast.dump(k.value))
                                        for k in c.keywords
                                        if k.arg != targ
                                    )
                                ),
                            )
                            pairs.setdefault(key, set()).add(kw.value.value)
                if {True, False} not in pairs.values():
                    findings.append(
                        CausalAuditFinding(
                            kind="missing_switch_contrast",
                            test_name="<suite>",
                            detail=(
                                f"Clause {clause.clause_id} toggles '{targ}', but suite only "
                                f"exercises {sorted(seen_bools)}; add an On vs Off contrastive pair "
                                f"on identical non-degenerate input."
                            ),
                            severity="error",
                        )
                    )

        # 2. Per-test Circular Oracle & Undefined-Domain pytest.raises checks
        for fn in test_funcs:
            # 2a. Circular oracle: assert f(...) == f(...) or same SUT attribute on both sides
            for node in ast.walk(fn):
                if isinstance(node, ast.Assert) and isinstance(node.test, ast.Compare):
                    if len(node.test.ops) == 1 and isinstance(node.test.ops[0], ast.Eq):
                        lhs_calls = {
                            _leaf_name(_call_name(c))
                            for c in ast.walk(node.test.left)
                            if isinstance(c, ast.Call)
                        }
                        rhs_calls = {
                            _leaf_name(_call_name(c))
                            for c in ast.walk(node.test.comparators[0])
                            if isinstance(c, ast.Call)
                        }
                        shared = (lhs_calls & rhs_calls) & target_leaves
                        if shared:
                            findings.append(
                                CausalAuditFinding(
                                    kind="circular_oracle",
                                    test_name=fn.name,
                                    detail=(
                                        f"Assertion compares target symbol(s) {sorted(shared)} "
                                        f"against themselves; derive expected oracle independently."
                                    ),
                                    severity="error",
                                )
                            )

            # 2b. Undocumented pytest.raises checks
            fn_src_lower = ast.dump(fn).lower() + " " + fn.name.lower()
            for node in ast.walk(fn):
                if isinstance(node, ast.With):
                    for item in node.items:
                        ctx = item.context_expr
                        if (
                            isinstance(ctx, ast.Call)
                            and _leaf_name(_call_name(ctx)) == "raises"
                        ):
                            exc_names = self._extract_exception_names(ctx)
                            # Check if any listed exception name is mentioned in docs
                            documented_any = any(
                                e.lower() in doc_lower for e in exc_names
                            )
                            # Check if test matches an UndefinedDomain description
                            matched_undef = self._matches_undefined_domain(
                                node, partition, target_leaves
                            )
                            calls = [
                                n
                                for stmt in node.body
                                for n in ast.walk(stmt)
                                if isinstance(n, ast.Call)
                            ]
                            empty = any(
                                not c.args
                                and not c.keywords
                                and _leaf_name(_call_name(c)) in target_leaves
                                for c in calls
                            )
                            if (
                                empty
                                and re.search(
                                    r"(?:no (?:arrays|inputs|arguments)|without (?:any )?arguments|zero arguments)",
                                    doc_lower,
                                )
                                and documented_any
                            ):
                                matched_undef = None
                            if matched_undef or (exc_names and not documented_any):
                                reason = (
                                    f"matches UndefinedDomain '{matched_undef}'"
                                    if matched_undef
                                    else f"exception(s) {exc_names} not documented in requirement/docs"
                                )
                                findings.append(
                                    CausalAuditFinding(
                                        kind="undefined_raises",
                                        test_name=fn.name,
                                        detail=f"pytest.raises({exc_names}) {reason}; quarantine to exploratory suite.",
                                        severity="error",
                                    )
                                )

        return findings

    def _extract_exception_names(self, call: ast.Call) -> List[str]:
        if not call.args:
            return []
        first = call.args[0]
        if isinstance(first, ast.Name):
            return [first.id]
        if isinstance(first, ast.Tuple):
            return [e.id for e in first.elts if isinstance(e, ast.Name)]
        return []

    def _matches_undefined_domain(self, node, partition, target_leaves):
        from .epistemic import _safe_eval_expr

        for stmt in node.body:
            for call in ast.walk(stmt):
                if not isinstance(call, ast.Call):
                    continue
                leaf = _leaf_name(_call_name(call))
                if target_leaves and leaf not in target_leaves:
                    continue
                try:
                    args = tuple(ast.literal_eval(a) for a in call.args)
                    kwargs = {k.arg: ast.literal_eval(k.value) for k in call.keywords}
                except (TypeError, ValueError):
                    continue
                for ud in partition.undefined_domains:
                    if ud.target_symbol and ud.target_symbol != _call_name(call):
                        continue
                    if ud.input_predicate and _safe_eval_expr(
                        ud.input_predicate,
                        dict(args=args, kwargs=kwargs, x=args[0] if args else None),
                    )[:2] == (True, True):
                        return ud.domain_id
                    if (
                        args
                        and args[0] is None
                        and re.search(r"\bnone(?:_|\b)", ud.condition.lower())
                    ):
                        return ud.domain_id
        return None


_SANDBOX_RUNNER = textwrap.dedent(
    """
    import ast, importlib, importlib.machinery, inspect, json, pathlib, sys, tempfile, types

    payload = json.loads(sys.stdin.read())
    test_code = payload["test_code"]
    target_symbol = payload["target_symbol"]
    input_binding = payload.get("input_binding")
    has_receiver = ("." in target_symbol.split(":")[-1])
    target_parts = target_symbol.split(":")[-1].split(".")
    target_leaf = target_parts[-1]
    target_receiver = target_parts[-2] if len(target_parts) >= 2 else None
    witness_val = eval(payload["value_expr"], {"__builtins__": {}}, {})

    def _parse_input_binding(raw):
        if raw is None or not str(raw).strip():
            return None
        s = str(raw).strip()
        try:
            call_ast = ast.parse(f"__f__({s})", mode="eval").body
            args = tuple(ast.literal_eval(a) for a in call_ast.args)
            kwargs = {kw.arg: ast.literal_eval(kw.value) for kw in call_ast.keywords}
            return (args, kwargs)
        except Exception:
            try:
                val = ast.literal_eval(s)
                return ((val,), {})
            except Exception:
                return None

    PARSED_BINDING = _parse_input_binding(input_binding)

    def _strict_eq(a, b):
        if type(a) is not type(b):
            return False
        if isinstance(a, (list, tuple)):
            return len(a) == len(b) and all(_strict_eq(x, y) for x, y in zip(a, b))
        if isinstance(a, dict):
            return a.keys() == b.keys() and all(_strict_eq(a[k], b[k]) for k in a)
        return a == b

    def _matches_binding(args, kwargs, binding):
        exp_args, exp_kwargs = binding
        if len(args) != len(exp_args) or set(kwargs.keys()) != set(exp_kwargs.keys()):
            return False
        return all(_strict_eq(a, b) for a, b in zip(args, exp_args)) and all(
            _strict_eq(kwargs[k], exp_kwargs[k]) for k in exp_kwargs
        )

    _STUB_EVENTS = []
    _RUNTIME_STATE = {
        "injected": 0,
        "seen_keys": set(),
        "ambiguous": False,
        "unmatched_stub": False,
    }

    class _DummyObj:
        def __init__(self, name="<stub>", is_target=False):
            self._name = name
            self._is_target = is_target
        def __call__(self, *a, **kw):
            if not self._is_target:
                _STUB_EVENTS.append(self._name)
            return _DummyObj(self._name + "()")
        def __getattr__(self, name):
            if has_receiver and name == target_leaf:
                return _DummyObj(f"{self._name}.{name}", is_target=True)
            return _DummyObj(f"{self._name}.{name}")

    class _StubLoader:
        def __init__(self, fullname):
            self.fullname = fullname
        def create_module(self, spec):
            mod = types.ModuleType(self.fullname)
            mod.__path__ = []
            def _getattr(name):
                if name == target_leaf:
                    return _DummyObj(f"{self.fullname}.{name}", is_target=True)
                return _DummyObj(f"{self.fullname}.{name}")
            mod.__getattr__ = _getattr
            return mod
        def exec_module(self, module):
            pass

    class _StubFinder:
        def find_spec(self, fullname, path, target=None):
            if fullname in sys.builtin_module_names:
                return None
            return importlib.machinery.ModuleSpec(fullname, _StubLoader(fullname))

    sys.meta_path.append(_StubFinder())

    def __BLINDCOURT_CALL__(orig_fn, *args, **kwargs):
        key = (repr(args), repr(sorted(kwargs.items())))
        _RUNTIME_STATE["seen_keys"].add(key)
        if PARSED_BINDING is not None:
            if _matches_binding(args, kwargs, PARSED_BINDING):
                _RUNTIME_STATE["injected"] += 1
                return witness_val
            if isinstance(orig_fn, _DummyObj):
                _RUNTIME_STATE["unmatched_stub"] = True
                return _DummyObj("unmatched_target_stub")
            return orig_fn(*args, **kwargs)
        # No explicit input_binding: only valid if a single unique (args, kwargs) is called
        if len(_RUNTIME_STATE["seen_keys"]) > 1:
            _RUNTIME_STATE["ambiguous"] = True
            return witness_val
        _RUNTIME_STATE["injected"] += 1
        return witness_val

    tree = ast.parse(test_code)

    def _matches_target(call_node):
        func = call_node.func
        if isinstance(func, ast.Name):
            return (not has_receiver) and func.id == target_leaf
        if isinstance(func, ast.Attribute):
            if not has_receiver or func.attr != target_leaf:
                return False
            if target_receiver and isinstance(func.value, ast.Name):
                return func.value.id.lower() == target_receiver.lower()
            return True
        return False

    class _WrapTargetCalls(ast.NodeTransformer):
        def __init__(self):
            self.wrapped = False
        def visit_Call(self, node):
            self.generic_visit(node)
            if _matches_target(node):
                self.wrapped = True
                return ast.Call(
                    func=ast.Name(id="__BLINDCOURT_CALL__", ctx=ast.Load()),
                    args=[node.func] + node.args,
                    keywords=node.keywords,
                )
            return node

    test_nodes = {}
    wrapped_tests = set()
    has_sg_factory = False

    for node in tree.body:
        if isinstance(node, ast.FunctionDef):
            if node.name.startswith("test_"):
                test_nodes[node.name] = node
                tr = _WrapTargetCalls()
                tr.visit(node)
                if tr.wrapped:
                    wrapped_tests.add(node.name)
            elif node.name == "check_case":
                tr = _WrapTargetCalls()
                tr.visit(node)
                if tr.wrapped:
                    has_sg_factory = True

    ast.fix_missing_locations(tree)

    class _MiniMonkeyPatch:
        def __init__(self):
            self._undo = []
        def setattr(self, target, name, value=None, raising=True):
            if isinstance(target, str):
                return
            had = hasattr(target, name)
            old = getattr(target, name, None)
            setattr(target, name, value)
            self._undo.append((target, name, had, old))
        def setenv(self, k, v):
            pass
        def delenv(self, k, raising=False):
            pass
        def undo(self):
            for t, n, had, old in reversed(self._undo):
                if had:
                    setattr(t, n, old)
                elif hasattr(t, n):
                    delattr(t, n)

    def _make_fixtures(sig):
        kwargs = {}
        cleanup = []
        for pname, param in sig.parameters.items():
            if param.default is not inspect.Parameter.empty:
                continue
            if pname in ("tmp_path", "tmpdir"):
                td = tempfile.mkdtemp(prefix="bc-fix-")
                kwargs[pname] = pathlib.Path(td)
            elif pname == "monkeypatch":
                mp = _MiniMonkeyPatch()
                kwargs[pname] = mp
                cleanup.append(mp.undo)
            elif pname in ("capsys", "capfd", "caplog"):
                kwargs[pname] = _DummyObj(pname)
            else:
                return None, cleanup
        return kwargs, cleanup

    ns = {"__BLINDCOURT_CALL__": __BLINDCOURT_CALL__}
    try:
        exec(compile(tree, "<blindcourt_probe>", "exec"), ns, ns)
    except Exception as exc:
        print(json.dumps({"error": f"module_exec_error:{type(exc).__name__}:{exc}", "results": {}}))
        sys.exit(0)

    # Provide stub for bare target_leaf if test didn't import it explicitly (e.g. snippet test)
    if (not has_receiver) and target_leaf not in ns:
        ns[target_leaf] = _DummyObj(target_leaf, is_target=True)

    results = {}

    def _run_callable(label, fn, call_kwargs=None, call_args=()):
        _STUB_EVENTS.clear()
        _RUNTIME_STATE["injected"] = 0
        _RUNTIME_STATE["seen_keys"] = set()
        _RUNTIME_STATE["ambiguous"] = False
        _RUNTIME_STATE["unmatched_stub"] = False
        try:
            fn(*call_args, **(call_kwargs or {}))
            if _RUNTIME_STATE["ambiguous"]:
                results[label] = {"passed": None, "detail": "ambiguous_multi_call_without_input_binding"}
            elif _RUNTIME_STATE["unmatched_stub"]:
                results[label] = {"passed": None, "detail": "unmatched_call_hit_stub"}
            elif _STUB_EVENTS:
                results[label] = {"passed": None, "detail": f"missing_helper_stubbed:{_STUB_EVENTS[0]}"}
            elif _RUNTIME_STATE["injected"] == 0:
                results[label] = {"passed": None, "detail": "target_call_not_executed"}
            else:
                results[label] = {"passed": True, "detail": "assertion_passed"}
        except AssertionError as ae:
            if _RUNTIME_STATE["ambiguous"]:
                results[label] = {"passed": None, "detail": "ambiguous_multi_call_without_input_binding"}
            elif _RUNTIME_STATE["unmatched_stub"]:
                results[label] = {"passed": None, "detail": "unmatched_call_hit_stub"}
            elif _RUNTIME_STATE["injected"] == 0:
                results[label] = {"passed": None, "detail": "target_call_not_executed"}
            else:
                results[label] = {"passed": False, "detail": f"AssertionError:{ae}"}
        except Exception as exc:
            results[label] = {"passed": None, "detail": f"RuntimeError:{type(exc).__name__}:{exc}"}

    for tname in test_nodes:
        if tname not in wrapped_tests:
            continue
        fn = ns.get(tname)
        if not callable(fn):
            continue
        sig = inspect.signature(fn)
        kw, cleanup = _make_fixtures(sig)
        if kw is None:
            results[tname] = {"passed": None, "detail": "unsupported_fixture_params"}
            continue
        try:
            _run_callable(tname, fn, call_kwargs=kw)
        finally:
            for c in cleanup:
                c()

    # SpecGuardBench build_cases / check_case compatibility
    if has_sg_factory and callable(ns.get("build_cases")) and callable(ns.get("check_case")):
        try:
            cases = list(ns["build_cases"]())
        except Exception as exc:
            results["build_cases"] = {"passed": None, "detail": f"build_cases_error:{exc}"}
            cases = []
        # If multiple cases exist without explicit input_binding, avoid sharing 1 witness across all cases
        if len(cases) > 1 and PARSED_BINDING is None:
            results["check_case"] = {"passed": None, "detail": "ambiguous_multi_sg_cases_without_input_binding"}
        else:
            for idx, case in enumerate(cases):
                _run_callable(f"check_case[{idx}]", ns["check_case"], call_args=(case,))

    print(json.dumps({"error": "", "results": results}))
    """
)


class ExecutableWitnessSandbox:
    """Executes real Python test assertions against certified y+ / y- witnesses."""

    def __init__(self, timeout_sec: int = 8) -> None:
        self.timeout_sec = timeout_sec

    def evaluate_witnesses(
        self,
        test_code: str,
        witnesses: List[WitnessCase],
    ) -> List[ClauseVerdict]:
        verdicts: List[ClauseVerdict] = []
        for w in witnesses:
            payload = {
                "test_code": test_code,
                "target_symbol": w.target_symbol,
                "value_expr": w.value_expr,
                "input_binding": w.input_binding,
            }
            try:
                proc = subprocess.run(
                    [sys.executable, "-I", "-B", "-c", _SANDBOX_RUNNER],
                    input=json.dumps(payload),
                    text=True,
                    capture_output=True,
                    timeout=self.timeout_sec,
                )
                if proc.returncode != 0 or not proc.stdout.strip():
                    verdicts.append(
                        ClauseVerdict(
                            test_name="<sandbox>",
                            witness_id=w.witness_id,
                            witness_kind=w.kind,
                            assertion_passed=None,
                            flagged_issue=None,
                            detail=f"sandbox_rc={proc.returncode}:{proc.stderr[:160]}",
                        )
                    )
                    continue
                out = json.loads(proc.stdout.strip().splitlines()[-1])
                if out.get("error"):
                    verdicts.append(
                        ClauseVerdict(
                            test_name="<module>",
                            witness_id=w.witness_id,
                            witness_kind=w.kind,
                            assertion_passed=None,
                            flagged_issue=None,
                            detail=out["error"],
                        )
                    )
                    continue
                for tname, info in out.get("results", {}).items():
                    passed = info["passed"]
                    flagged: Optional[str] = None
                    if w.kind == "y_plus" and passed is False:
                        flagged = "over_constrained"
                    elif w.kind == "y_minus" and passed is True:
                        flagged = "weak_assertion"
                    verdicts.append(
                        ClauseVerdict(
                            test_name=tname,
                            witness_id=w.witness_id,
                            witness_kind=w.kind,
                            assertion_passed=passed,
                            flagged_issue=flagged,
                            detail=info.get("detail", ""),
                        )
                    )
            except subprocess.TimeoutExpired:
                verdicts.append(
                    ClauseVerdict(
                        test_name="<sandbox>",
                        witness_id=w.witness_id,
                        witness_kind=w.kind,
                        assertion_passed=None,
                        flagged_issue=None,
                        detail="sandbox_timeout",
                    )
                )
        return verdicts
