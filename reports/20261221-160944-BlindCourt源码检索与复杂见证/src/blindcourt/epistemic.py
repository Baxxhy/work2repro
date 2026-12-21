"""Design Point 1: Blindfolded Devil's Advocate & Three-Valued Epistemic Kernel.

Enforces:
1. Quote-span grounding: every MustHoldClause must anchor to the requirement text.
2. Three-valued witness filtering (Must-Accept / Must-Reject / Unknown):
   - Any proposed y+ that violates a MustHold necessary condition (e.g. [""] for email
     extraction where necessary condition requires '@' in every element) is REJECTED
     as MUST_REJECT rather than allowed to poison test refinement.
   - Any proposed y- that actually satisfies ALL MustHold necessary conditions is
     downgraded to UNKNOWN (not a guaranteed violation).
3. Optional Z3 consistency & numeric relational boundary verification (with clean
   pure-Python fallback if z3 is unavailable in the runtime).
"""

from __future__ import annotations

import ast
import re
from typing import Any, Dict, List, Optional, Tuple

from .models import (
    BlindSpecInput,
    EpistemicPartition,
    EpistemicState,
    FreeDOF,
    MustHoldClause,
    WitnessCase,
)

try:
    import z3  # type: ignore

    HAS_Z3 = True
except Exception:
    z3 = None
    HAS_Z3 = False


SAFE_BUILTINS: Dict[str, Any] = {
    "all": all,
    "any": any,
    "bool": bool,
    "dict": dict,
    "float": float,
    "int": int,
    "isinstance": isinstance,
    "len": len,
    "list": list,
    "max": max,
    "min": min,
    "set": set,
    "sorted": sorted,
    "str": str,
    "sum": sum,
    "tuple": tuple,
    "abs": abs,
    "round": round,
    "None": None,
    "True": True,
    "False": False,
}


def _normalize_ws(text: str) -> str:
    return re.sub(r"\s+", " ", text or "").strip().lower()


def _safe_eval_expr(
    expr: str, env: Optional[Dict[str, Any]] = None
) -> Tuple[bool, Any, str]:
    """Evaluate a restricted side-effect-free Python expression."""
    try:
        tree = ast.parse(expr, mode="eval")
    except SyntaxError as exc:
        return False, None, f"syntax_error: {exc}"

    if isinstance(tree.body,ast.Call) and isinstance(tree.body.func,ast.Name) and tree.body.func.id in {"RaiseWitness","AttrProxy"}:
        from .native import value
        try:
            return True,value(tree.body),""
        except (TypeError,ValueError,SyntaxError) as exc:
            return False,None,str(exc)
    if sum(1 for _ in ast.walk(tree)) > 200:
        return False, None, "expression_too_complex"
    for node in ast.walk(tree):
        if isinstance(node, (ast.Pow, ast.LShift, ast.RShift, ast.NamedExpr)):
            return False, None, "disallowed_operation"
        if isinstance(node, ast.Call) and not (
            isinstance(node.func, ast.Name)
            and node.func.id in SAFE_BUILTINS
            or isinstance(node.func, ast.Attribute)
            and node.func.attr
            in {
                "get",
                "keys",
                "values",
                "items",
                "startswith",
                "endswith",
                "strip",
                "split",
                "lower",
                "upper",
                "isdigit",
                "count",
            }
        ):
            return False, None, "disallowed_call"
        if isinstance(node, (ast.Import, ast.ImportFrom, ast.Lambda)):
            return False, None, "disallowed_ast_node"
        if isinstance(node, ast.Attribute) and node.attr.startswith("__"):
            return False, None, "disallowed_dunder_attr"
        if isinstance(node, ast.Name) and node.id.startswith("__"):
            return False, None, "disallowed_dunder_name"

    scope: Dict[str, Any] = {"__builtins__": {}}
    scope.update(SAFE_BUILTINS)
    if env:
        scope.update(env)
    try:
        val = eval(compile(tree, "<epistemic_expr>", "eval"), scope, {})
        return True, val, ""
    except Exception as exc:
        return False, None, f"eval_error: {type(exc).__name__}: {exc}"


class ThreeValuedEpistemicKernel:
    """Formal three-valued arbiter for BlindSpecInput partitions and witnesses."""

    def __init__(self, strict_quote_check: bool = True) -> None:
        self.strict_quote_check = strict_quote_check

    def verify_quote_grounding(self, spec: BlindSpecInput, quote: str) -> bool:
        """Verify that a clause's cited quote appears contiguously in requirement or public docs.

        Uses exact normalized substring matching (ignoring punctuation/case/whitespace only)
        so numbers or phrases from different clauses can never be swapped.
        """
        if not quote or not quote.strip():
            return False

        def _norm_tokens(s: str) -> str:
            return " ".join(
                re.findall(r"[\w]+(?:\.[0-9]+)?|<=|>=|<|>|!=|==", (s or "").lower())
            )

        haystack = _norm_tokens(spec.requirement + "\n" + spec.public_docs)
        needle = _norm_tokens(quote)
        if not needle:
            return False
        return f" {needle} " in f" {haystack} "

    def check_numeric_law_consistency(
        self,
        law_a: str,
        law_r: str,
        var_names: Optional[List[str]] = None,
    ) -> Tuple[Optional[bool], str]:
        """Check whether A(y) AND R(y) is satisfiable (contradictory evidence) via Z3.

        Returns:
            (True, model_str) if contradictory (SAT),
            (False, "unsat") if consistent,
            (None, reason) if not numeric-encodable or Z3 unavailable.
        """
        if not HAS_Z3 or not law_a or not law_r:
            return None, "z3_unavailable_or_empty"
        names = var_names or sorted(
            set(re.findall(r"\b[a-zA-Z_][a-zA-Z0-9_]*\b", law_a + " " + law_r))
            - set(SAFE_BUILTINS.keys())
            - {"and", "or", "not"}
        )
        if not names:
            return None, "no_symbolic_vars"
        try:
            z3_vars = {n: z3.Real(n) for n in names}
            solver = z3.Solver()
            solver.set("timeout", 1000)

            def to_z3(expr_str: str):
                tree = ast.parse(expr_str, mode="eval").body
                return self._ast_to_z3(tree, z3_vars)

            solver.add(to_z3(law_a))
            solver.add(to_z3(law_r))
            res = solver.check()
            if res == z3.sat:
                return True, str(solver.model())
            if res == z3.unsat:
                return False, "unsat"
            return None, "unknown"
        except Exception as exc:
            return None, f"z3_encode_skip: {exc}"

    def _ast_to_z3(self, node: ast.AST, env: Dict[str, Any]) -> Any:
        if isinstance(node, ast.Constant) and isinstance(node.value, bool):
            return z3.BoolVal(node.value)
        if isinstance(node, ast.Constant) and isinstance(node.value, str):
            return z3.StringVal(node.value)
        if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
            return z3.RealVal(node.value)
        if isinstance(node, ast.Name) and node.id in env:
            return env[node.id]
        if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.USub):
            return -self._ast_to_z3(node.operand, env)
        if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.Not):
            return z3.Not(self._ast_to_z3(node.operand, env))
        if isinstance(node, ast.BinOp):
            left = self._ast_to_z3(node.left, env)
            right = self._ast_to_z3(node.right, env)
            if isinstance(node.op, ast.Add):
                return left + right
            if isinstance(node.op, ast.Sub):
                return left - right
            if isinstance(node.op, ast.Mult):
                return left * right
        if isinstance(node, ast.BoolOp):
            vals = [self._ast_to_z3(v, env) for v in node.values]
            return z3.And(*vals) if isinstance(node.op, ast.And) else z3.Or(*vals)
        if isinstance(node, ast.Compare):
            parts = []
            left = self._ast_to_z3(node.left, env)
            for op, comp in zip(node.ops, node.comparators):
                right = self._ast_to_z3(comp, env)
                if isinstance(op, (ast.Eq, ast.Is)):
                    parts.append(left == right)
                elif isinstance(op, (ast.NotEq, ast.IsNot)):
                    parts.append(left != right)
                elif isinstance(op, ast.Lt):
                    parts.append(left < right)
                elif isinstance(op, ast.LtE):
                    parts.append(left <= right)
                elif isinstance(op, ast.Gt):
                    parts.append(left > right)
                elif isinstance(op, ast.GtE):
                    parts.append(left >= right)
                else:
                    raise ValueError(f"unsupported_op: {type(op).__name__}")
                left = right
            return z3.And(*parts) if len(parts) > 1 else parts[0]
        raise ValueError(f"unsupported_node: {type(node).__name__}")

    def _check_precondition(
        self, clause: MustHoldClause, w: WitnessCase
    ) -> Optional[bool]:
        """Evaluate clause.precondition against w.input_binding if both are concrete expressions.

        Returns True if satisfied, False if violated, None if non-evaluable / unbound.
        """
        pre = (clause.precondition or "").strip()
        if not pre or w.input_binding is None:
            return None
        raw = str(w.input_binding).strip()
        env: Dict[str, Any] = {}
        try:
            call_ast = ast.parse(f"__f__({raw})", mode="eval").body
            if isinstance(call_ast, ast.Call):
                env["args"] = tuple(ast.literal_eval(a) for a in call_ast.args)
                env["kwargs"] = {
                    k.arg: ast.literal_eval(k.value) for k in call_ast.keywords
                }
                for kw in call_ast.keywords:
                    if kw.arg:
                        env[kw.arg] = ast.literal_eval(kw.value)
                if call_ast.args:
                    val = ast.literal_eval(call_ast.args[0])
                    env.setdefault("x", val)
                    if clause.control_factor and clause.control_factor.isidentifier():
                        env.setdefault(clause.control_factor, val)
        except Exception:
            try:
                val = ast.literal_eval(raw)
                env["x"] = val
                if clause.control_factor and clause.control_factor.isidentifier():
                    env[clause.control_factor] = val
            except Exception:
                return None
        if not env:
            return None
        ok, res, _ = _safe_eval_expr(pre, env)
        return bool(res) if ok else None

    def filter_and_certify(
        self,
        spec: BlindSpecInput,
        raw_partition: EpistemicPartition,
    ) -> EpistemicPartition:
        """Certify quotes, run Z3 consistency checks, and filter witnesses via three-valued logic.

        Three-valued rules:
        - A y_plus witness is MUST_ACCEPT ONLY if it passes necessary_predicate AND has
          explicit positive compliance backing (sufficient_predicate, relational_law, or
          declared FreeDOF). Passing a loose necessary condition alone stays UNKNOWN.
        - A y_minus witness is MUST_REJECT ONLY if an explicit non-empty necessary_predicate
          or relational_law is actually violated. Empty predicates keep y_minus as UNKNOWN.
        - If the exact same observation appears in both y_plus and y_minus for the same
          clause/target, both are marked UNKNOWN and recorded as a consistency conflict.
        """
        certified_clauses: List[MustHoldClause] = []
        clause_map: Dict[str, MustHoldClause] = {}
        invalid_sufficient_clauses: Dict[str, str] = {}
        conflicts: List[str] = list(raw_partition.consistency_conflicts)
        dof_map: Dict[str, FreeDOF] = {d.dof_id: d for d in raw_partition.free_dof}

        for clause in raw_partition.must_hold:
            if self.strict_quote_check and not self.verify_quote_grounding(
                spec, clause.quote
            ):
                conflicts.append(f"ungrounded_clause:{clause.clause_id}")
                continue
            # Wire Z3 into ACTUAL decision-making:
            # 1) If both sufficient_predicate (A) and relational_law/necessary_predicate (L) exist,
            #    check if A(y) AND NOT L(y) is SAT -> proves A is too wide and allows requirement violations!
            # 2) Otherwise if relational_law exists, check if relational_law is satisfiable against itself.
            law_for_z3 = " and ".join(
                "(" + s + ")"
                for s in dict.fromkeys(
                    (clause.relational_law, clause.necessary_predicate)
                )
                if s.strip()
            )
            if clause.sufficient_predicate.strip() and law_for_z3:
                too_wide, model_str = self.check_numeric_law_consistency(
                    clause.sufficient_predicate,
                    f"not ({law_for_z3})",
                )
                if too_wide is True:
                    invalid_sufficient_clauses[clause.clause_id] = model_str
                    conflicts.append(
                        f"z3_sufficient_violates_law:{clause.clause_id}:counterexample={model_str}"
                    )

            certified_clauses.append(clause)
            clause_map[clause.clause_id] = clause

        # Pre-detect conflicting labels on the exact same (clause_id, target_symbol, value)
        def _eval_key(w: WitnessCase) -> Optional[Tuple[str, str, str]]:
            ok_v, v, _ = _safe_eval_expr(w.value_expr)
            if not ok_v:
                return None
            return (
                w.clause_id,
                w.target_symbol,
                repr(v),
                w.input_binding or "",
                w.observable,
            )

        plus_keys = {
            k for w in raw_partition.y_plus_witnesses if (k := _eval_key(w)) is not None
        }
        minus_keys = {
            k
            for w in raw_partition.y_minus_witnesses
            if (k := _eval_key(w)) is not None
        }
        conflicting_obs = plus_keys & minus_keys
        for ck in sorted(conflicting_obs):
            conflicts.append(f"conflicting_witness_labels:{ck[0]}:{ck[1]}:{ck[2]}")

        valid_y_plus: List[WitnessCase] = []
        valid_y_minus: List[WitnessCase] = []
        rejected: List[WitnessCase] = []

        # 1. Certify y+ (Compliant DOF variants)
        for w in raw_partition.y_plus_witnesses:
            ok_val, y_val, err = _safe_eval_expr(w.value_expr)
            if not ok_val:
                w.epistemic_state = EpistemicState.UNKNOWN
                w.filter_reason = f"unparseable_value:{err}"
                rejected.append(w)
                continue

            if _eval_key(w) in conflicting_obs:
                w.epistemic_state = EpistemicState.UNKNOWN
                w.filter_reason = "conflicting_labels_same_observation"
                rejected.append(w)
                continue

            clause = clause_map.get(w.clause_id)
            if clause is None:
                w.epistemic_state = EpistemicState.UNKNOWN
                w.filter_reason = "unknown_or_ungrounded_clause"
                rejected.append(w)
                continue

            dof = dof_map.get(w.dof_id)
            mismatched_dof = w.dof_id and (
                not dof
                or dof.clause_id not in (None, w.clause_id)
                or dof.target_symbol not in (None, w.target_symbol)
                or dof.observable not in (None, w.observable)
            )
            if (
                clause.target_symbol and clause.target_symbol != w.target_symbol
            ) or clause.observable != w.observable:
                w.epistemic_state = EpistemicState.UNKNOWN
                w.filter_reason = "evidence_scope_mismatch"
                rejected.append(w)
                continue
            if _safe_eval_expr(clause.domain or "True", {"y": y_val})[:2] != (
                True,
                True,
            ):
                w.epistemic_state = EpistemicState.UNKNOWN
                w.filter_reason = "outside_declared_domain"
                rejected.append(w)
                continue
            pre = self._check_precondition(clause, w)
            if pre is False or (
                pre is None
                and re.search(r"\b(?:x|args|kwargs)\b", clause.precondition)
                and any(z in clause.precondition for z in ("=", ">", "<", "(", "["))
            ):
                w.epistemic_state = EpistemicState.UNKNOWN
                w.filter_reason = f"precondition_not_satisfied:{clause.precondition}"
                rejected.append(w)
                continue

            # Check ALL mandatory constraints (necessary_predicate AND relational_law) first!
            violated_mandatory = False
            for mandatory_expr in (
                clause.necessary_predicate.strip(),
                clause.relational_law.strip(),
            ):
                if not mandatory_expr:
                    continue
                ok_pred, holds, perr = _safe_eval_expr(mandatory_expr, {"y": y_val})
                if not ok_pred:
                    w.epistemic_state = EpistemicState.UNKNOWN
                    w.filter_reason = f"mandatory_pred_error:{perr}"
                    rejected.append(w)
                    violated_mandatory = True
                    break
                if not bool(holds):
                    w.epistemic_state = EpistemicState.MUST_REJECT
                    w.filter_reason = f"violates_mandatory_predicate:{mandatory_expr}"
                    rejected.append(w)
                    violated_mandatory = True
                    break
            if violated_mandatory:
                continue

            # Positive compliance backing MUST be explicitly bound (NEVER `or has_any_dof`!):
            has_positive_backing = False
            if clause.sufficient_predicate.strip():
                if clause.clause_id in invalid_sufficient_clauses:
                    w.epistemic_state = EpistemicState.UNKNOWN
                    w.filter_reason = f"sufficient_predicate_refuted_by_z3:{invalid_sufficient_clauses[clause.clause_id]}"
                    rejected.append(w)
                    continue
                ok_s, s_holds, _ = _safe_eval_expr(
                    clause.sufficient_predicate, {"y": y_val}
                )
                if ok_s and bool(s_holds):
                    has_positive_backing = True
            elif clause.relational_law.strip():
                ok_r, r_holds, _ = _safe_eval_expr(clause.relational_law, {"y": y_val})
                if ok_r and bool(r_holds):
                    has_positive_backing = True
            elif w.dof_id and w.dof_id in dof_map:
                dof = dof_map[w.dof_id]
                clause_ok = (dof.clause_id is None) or (dof.clause_id == w.clause_id)
                target_ok = (dof.target_symbol is None) or (
                    dof.target_symbol == w.target_symbol
                )
                obs_ok = (dof.observable is None) or (
                    dof.observable.lower() == w.observable.lower()
                )
                if dof.observable is None and w.observable.lower() == "return":
                    dim_low = (dof.dimension or "").lower()
                    if (
                        any(
                            ch in dim_low
                            for ch in (
                                "log",
                                "stderr",
                                "stdout",
                                "warning_text",
                                "message_text",
                            )
                        )
                        and "return" not in dim_low
                    ):
                        obs_ok = False
                if clause_ok and target_ok and obs_ok:
                    has_positive_backing = True

            if mismatched_dof or not has_positive_backing:
                w.epistemic_state = EpistemicState.UNKNOWN
                w.filter_reason = "no_scoped_positive_backing_for_must_accept"
                rejected.append(w)
                continue

            w.epistemic_state = EpistemicState.MUST_ACCEPT
            w.filter_reason = "certified_compliant_dof"
            valid_y_plus.append(w)

        # 2. Certify y- (Deceptive violating outputs)
        for w in raw_partition.y_minus_witnesses:
            ok_val, y_val, err = _safe_eval_expr(w.value_expr)
            if not ok_val:
                w.epistemic_state = EpistemicState.UNKNOWN
                w.filter_reason = f"unparseable_value:{err}"
                rejected.append(w)
                continue

            if _eval_key(w) in conflicting_obs:
                w.epistemic_state = EpistemicState.UNKNOWN
                w.filter_reason = "conflicting_labels_same_observation"
                rejected.append(w)
                continue

            clause = clause_map.get(w.clause_id)
            if clause is None:
                w.epistemic_state = EpistemicState.UNKNOWN
                w.filter_reason = "unknown_or_ungrounded_clause"
                rejected.append(w)
                continue

            dof = dof_map.get(w.dof_id)
            mismatched_dof = w.dof_id and (
                not dof
                or dof.clause_id not in (None, w.clause_id)
                or dof.target_symbol not in (None, w.target_symbol)
                or dof.observable not in (None, w.observable)
            )
            if (
                mismatched_dof
                or (clause.target_symbol and clause.target_symbol != w.target_symbol)
                or clause.observable != w.observable
            ):
                w.epistemic_state = EpistemicState.UNKNOWN
                w.filter_reason = "evidence_scope_mismatch"
                rejected.append(w)
                continue
            if _safe_eval_expr(clause.domain or "True", {"y": y_val})[:2] != (
                True,
                True,
            ):
                w.epistemic_state = EpistemicState.UNKNOWN
                w.filter_reason = "outside_declared_domain"
                rejected.append(w)
                continue
            pre = self._check_precondition(clause, w)
            if pre is False or (
                pre is None
                and re.search(r"\b(?:x|args|kwargs)\b", clause.precondition)
                and any(z in clause.precondition for z in ("=", ">", "<", "(", "["))
            ):
                w.epistemic_state = EpistemicState.UNKNOWN
                w.filter_reason = f"precondition_not_satisfied:{clause.precondition}"
                rejected.append(w)
                continue

            mandatory_preds = [
                p
                for p in (
                    clause.necessary_predicate.strip(),
                    clause.relational_law.strip(),
                )
                if p
            ]
            if not mandatory_preds:
                w.epistemic_state = EpistemicState.UNKNOWN
                w.filter_reason = "empty_negative_predicate_cannot_prove_violation"
                rejected.append(w)
                continue

            violated_any = False
            pred_error = None
            for pred in mandatory_preds:
                ok_pred, holds, perr = _safe_eval_expr(pred, {"y": y_val})
                if not ok_pred:
                    pred_error = perr
                    continue
                if not bool(holds):
                    violated_any = True
                    break

            if not violated_any:
                w.epistemic_state = EpistemicState.UNKNOWN
                w.filter_reason = (
                    f"necessary_pred_error:{pred_error}"
                    if pred_error
                    else "satisfies_all_mandatory_predicates_not_proven_violation"
                )
                rejected.append(w)
                continue

            w.epistemic_state = EpistemicState.MUST_REJECT
            w.filter_reason = "certified_clause_violation"
            valid_y_minus.append(w)

        return EpistemicPartition(
            must_hold=certified_clauses,
            free_dof=list(raw_partition.free_dof),
            undefined_domains=list(raw_partition.undefined_domains),
            y_plus_witnesses=valid_y_plus,
            y_minus_witnesses=valid_y_minus,
            rejected_witnesses=rejected,
            consistency_conflicts=conflicts,
        )
