"""Part 1: Spec-Mutation & Z3 Tight-Boundary Verification for Formal Spec Fidelity.

Addresses the core autoformalization fidelity question ("Who guards the first
translation from NL requirement to formal spec?"):
1. Extracts tight boundary points & minimal semantic perturbations of a numeric
   or relational spec law (via Z3 when installed, with a clean AST boundary
   extractor fallback when Z3 is unavailable).
2. Translates each tight boundary point into a concrete plain-language question
   for a blindfolded oracle/verifier that NEVER sees the formal formula.
3. Detects boundary distortions (e.g., translating "at least 8" as "> 8", or
   "between 0 and 100 inclusive" as "0 < y <= 100") and automatically synthesizes
   certified near-boundary y+ and y- witnesses from the verified spec.
"""

from __future__ import annotations

import ast, copy, math
from dataclasses import dataclass, field
from typing import Any, Callable, Dict, List, Optional

from .epistemic import HAS_Z3, ThreeValuedEpistemicKernel, _safe_eval_expr
from .models import WitnessCase

if HAS_Z3:
    import z3  # type: ignore


@dataclass
class BoundaryProbe:
    """A concrete tight-boundary point extracted from a formal spec law."""

    clause_id: str
    var_name: str
    value: Any
    spec_verdict: bool  # True = formula allows this value; False = formula forbids it
    question: str  # Plain-language question for blind NL check (formula hidden!)
    mutation_origin: str = ""
    binding: Optional[str] = None


@dataclass
class SpecVerificationReport:
    """Result of verifying a MustHoldClause's formal law against the NL requirement."""

    clause_id: str
    law: str
    is_valid: bool
    used_z3: bool
    boundary_probes: List[BoundaryProbe] = field(default_factory=list)
    mismatches: List[Dict[str, Any]] = field(default_factory=list)
    generated_y_plus: List[WitnessCase] = field(default_factory=list)
    generated_y_minus: List[WitnessCase] = field(default_factory=list)
    status: str = "unknown"
    reason: str = ""
    pruned: int = 0
    revoked_sufficient: bool = False


# Type for blind boundary oracle: (requirement_text, plain_question, value) -> Optional[bool]
# Returns True if NL requirement ALLOWS the value, False if NL FORBIDS it, None if Unknown.
BlindBoundaryJudge = Callable[[str, str, Any], Optional[bool]]


def symbolic(c):
    if c.value_type == "dict" or (
        c.value_type == "object"
        and "isinstance(y, dict)" in (c.domain + " " + c.necessary_predicate)
    ):
        from .keyset import keyset_solver

        return keyset_solver(c)
    if c.value_type not in ("int", "real", "str", "bool", "exception", "float"):
        raise ValueError("unsupported observation type")
    y = {"int": z3.Int, "bool": z3.Bool, "str": z3.String, "exception": z3.String}.get(
        c.value_type, z3.Real
    )("y")

    class TypedDomain(ast.NodeTransformer):
        def visit_Call(self, n):
            if (
                isinstance(n.func, ast.Name)
                and n.func.id == "isinstance"
                and len(n.args) == 2
                and ast.unparse(n.args[0]) == "y"
            ):
                types = (
                    n.args[1].elts if isinstance(n.args[1], ast.Tuple) else [n.args[1]]
                )
                target = {
                    "int": "int",
                    "str": "str",
                    "bool": "bool",
                    "exception": "str",
                    "real": "float",
                }.get(c.value_type)
                if target and target in {ast.unparse(t) for t in types}:
                    return ast.Constant(True)
            return n

    def enc(text):
        node = TypedDomain().visit(ast.parse(text, mode="eval").body)
        if (
            isinstance(node, ast.Compare)
            and len(node.ops) == 1
            and isinstance(node.ops[0], (ast.Is, ast.IsNot))
        ):
            node.ops[0] = ast.Eq() if isinstance(node.ops[0], ast.Is) else ast.NotEq()
        return ThreeValuedEpistemicKernel()._ast_to_z3(node, {"y": y})

    return y, enc


def decode(value):
    if z3.is_int_value(value):
        return value.as_long()
    if z3.is_rational_value(value):
        a, b = value.numerator_as_long(), value.denominator_as_long()
        return a if b == 1 else a / b
    if z3.is_string_value(value):
        return value.as_string()
    if z3.is_true(value) or z3.is_false(value):
        return z3.is_true(value)
    raise ValueError("unsupported model")


class SpecMutationVerifier:
    """Verifies formal spec fidelity via boundary perturbation + Z3 diff + blind back-translation."""

    def __init__(self, kernel: Optional[ThreeValuedEpistemicKernel] = None) -> None:
        self.kernel = kernel or ThreeValuedEpistemicKernel()

    def generate_law_mutations(self, law):
        try:
            tree = ast.parse(law, mode="eval")
        except SyntaxError:
            return []
        swap = {
            ast.Lt: ast.LtE,
            ast.LtE: ast.Lt,
            ast.Gt: ast.GtE,
            ast.GtE: ast.Gt,
            ast.In: ast.NotIn,
            ast.NotIn: ast.In,
            ast.And: ast.Or,
            ast.Or: ast.And,
        }
        mutations = []
        for i, node in enumerate(ast.walk(tree)):
            t = copy.deepcopy(tree)
            n = list(ast.walk(t))[i]
            if isinstance(node, ast.Constant) and type(node.value) is bool:
                n.value = not node.value
                mutations.append(("polarity", ast.unparse(t)))
            if isinstance(n, ast.BoolOp):
                n.op = swap[type(n.op)]()
                mutations.append(("connective", ast.unparse(t)))
            if isinstance(n, ast.Compare):
                for j, op in enumerate(n.ops):
                    if type(op) in swap:
                        n.ops[j] = swap[type(op)]()
                        mutations.append((type(op).__name__, ast.unparse(t)))
                        n.ops[j] = op
        return mutations

    def extract_tight_boundaries(self, clause, var_name="y"):
        from .coverage import EXAMPLE

        self.pruned = 0
        self.solved = False
        self.revoked = False
        law = " and ".join(
            "(" + s + ")"
            for s in dict.fromkeys((clause.relational_law, clause.necessary_predicate))
            if s.strip()
        )
        if not law or EXAMPLE.search(clause.quote.strip()):
            return [], False
        candidates = []
        try:
            tree = ast.parse(law, mode="eval")
        except SyntaxError:
            return [], False
        if HAS_Z3:
            try:
                y, enc = symbolic(clause)
                dom = enc(clause.domain or "True")
                original = enc(law)

                def solve(cond):
                    s = z3.Solver()
                    s.set(timeout=700)
                    s.add(dom, cond)
                    result = s.check()
                    if result == z3.sat:
                        if callable(y):
                            return y(s.model())
                        return decode(s.model().eval(y, model_completion=True))
                    if result == z3.unknown:
                        raise ValueError("indeterminate query")
                    if result == z3.unsat:
                        self.pruned += 1
                    return None

                if clause.sufficient_predicate:
                    self.revoked = (
                        solve(
                            z3.And(enc(clause.sufficient_predicate), z3.Not(original))
                        )
                        is not None
                    )
                for tag, m in self.generate_law_mutations(law):
                    pt = solve(z3.Xor(original, enc(m)))
                    if pt is not None:
                        candidates.append((pt, "z3_xor:" + tag))
                for test, tag in [
                    (original, "allowed"),
                    (z3.Not(original), "forbidden"),
                ]:
                    pt = solve(test)
                    if pt is not None:
                        candidates.append((pt, "z3_" + tag))
                    elif tag == "allowed":
                        return [], False
                self.solved = bool(candidates)
            except (ValueError, TypeError, SyntaxError, z3.Z3Exception):
                pass
        for n in ast.walk(tree):
            if isinstance(n, ast.Constant) and type(n.value) in (int, float):
                v = n.value
                if (
                    clause.value_type == "real"
                    and "int, float" not in law
                    or type(v) is float
                ):
                    near = [
                        math.nextafter(v, -math.inf),
                        v,
                        math.nextafter(v, math.inf),
                    ]
                else:
                    near = [v - 1, v, v + 1]
                candidates.extend((x, "neighbor") for x in near)
        out = []
        seen = set()
        for v, tag in candidates:
            if clause.value_type == "exception" and not (
                type(v) is str and v.isidentifier()
            ):
                v = "NO_RAISE"
            if (type(v), repr(v)) in seen:
                continue
            seen.add((type(v), repr(v)))
            e = {var_name: v}
            if _safe_eval_expr(clause.domain or "True", e)[:2] != (True, True):
                continue
            ok, holds, _ = _safe_eval_expr(law, e)
            if not ok or type(holds) is not bool:
                continue
            context = clause.input_binding
            if context == "":
                context = "no arguments (empty positional and keyword arguments)"
            elif context is None:
                context = clause.precondition
            question = f"For {clause.target_symbol or 'the target'} on input {context}, is {clause.observable} {v!r} allowed?"
            if isinstance(v, dict):
                keys = sorted(
                    {
                        n.left.value
                        for n in ast.walk(tree)
                        if isinstance(n, ast.Compare)
                        and isinstance(n.left, ast.Constant)
                        and type(n.left.value) is str
                    }
                )
                observation = {k: ("present" if k in v else "absent") for k in keys}
                question = f"On input {context}, is this key presence consistent with the requirement, ignoring all other fields and values? {observation!r}"
            out.append(
                BoundaryProbe(
                    clause.clause_id,
                    var_name,
                    v,
                    holds,
                    question,
                    tag,
                )
            )
        if (
            clause.input_type in {"int", "real", "bool", "str"}
            and "x" in clause.precondition
        ):
            try:
                from .input_boundary import distinguish_trigger

                extra, count = distinguish_trigger(
                    clause, law, self.generate_law_mutations
                )
                out.extend(extra)
                self.pruned += count
            except (KeyError, ValueError, TypeError, SyntaxError):
                self.solved = False
            except Exception as exc:
                if not HAS_Z3 or not isinstance(exc, z3.Z3Exception):
                    raise
                self.solved = False
        return out, self.solved

    def verify_clause(
        self, spec, clause, blind_judge=None, target_symbol=None, var_name="y"
    ):
        law = " and ".join(
            "(" + s + ")"
            for s in dict.fromkeys((clause.relational_law, clause.necessary_predicate))
            if s.strip()
        )
        probes, used = self.extract_tight_boundaries(clause, var_name)
        rep = SpecVerificationReport(
            clause.clause_id,
            law,
            False,
            used,
            probes,
            pruned=self.pruned,
            revoked_sufficient=self.revoked,
        )
        if not self.kernel.verify_quote_grounding(spec, clause.quote):
            rep.reason = "ungrounded"
            return rep
        from .keyset import literal_alignment

        suggestion = literal_alignment(clause)
        if suggestion:
            rep.status = "conflict"
            rep.reason = "literal_alignment_required: " + repr(suggestion)
            return rep
        if not probes or not blind_judge:
            rep.reason = "no_probes_or_judge"
            return rep
        if hasattr(blind_judge, "batch"):
            answers = blind_judge.batch(
                (spec.requirement + "\n" + spec.public_docs).strip(),
                [p.question for p in probes],
            )
        else:
            answers = [
                blind_judge(spec.requirement, p.question, p.value) for p in probes
            ]
        for i, p in enumerate(probes):
            answer = answers[i] if i < len(answers) else None
            if type(answer) is not bool:
                continue
            if answer != p.spec_verdict:
                rep.mismatches.append(
                    dict(
                        clause_id=clause.clause_id,
                        value=p.value,
                        input_binding=p.binding
                        if p.binding is not None
                        else clause.input_binding,
                        spec_says="allowed" if p.spec_verdict else "forbidden",
                        nl_says="allowed" if answer else "forbidden",
                        origin=p.mutation_origin,
                    )
                )
                continue
            # A condition that did not fire cannot authorize a new positive observation.
            if (p.binding is not None or isinstance(p.value, dict)) and answer:
                continue
            w = WitnessCase(
                f"boundary_{clause.clause_id}_{i}",
                clause.clause_id,
                "y_plus" if answer else "y_minus",
                target_symbol
                or clause.target_symbol
                or (spec.entry_points or ["target"])[0],
                repr(p.value),
                p.mutation_origin,
                input_binding=p.binding
                if p.binding is not None
                else clause.input_binding,
                observable=clause.observable,
            )
            (rep.generated_y_plus if answer else rep.generated_y_minus).append(w)
        if rep.mismatches:
            rep.status = "conflict"
            rep.reason = "semantic_difference"
        elif len(answers) != len(probes) or any(type(a) is not bool for a in answers):
            rep.reason = "unresolved_boundary"
        else:
            rep.is_valid = True
            rep.status = "checked" if used else "sampled"
        return rep
