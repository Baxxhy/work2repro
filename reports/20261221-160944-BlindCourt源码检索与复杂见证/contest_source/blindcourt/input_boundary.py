"""Look for a concrete input/output pair that distinguishes two trigger conditions."""

import ast
from .epistemic import HAS_Z3, ThreeValuedEpistemicKernel


def distinguish_trigger(clause, law, mutations):
    if (
        not HAS_Z3
        or clause.input_type not in {"int", "bool", "real", "str"}
        or not clause.precondition
    ):
        return [], 0
    import z3
    from .spec_verifier import symbolic, decode, BoundaryProbe

    types = {"int": z3.Int, "real": z3.Real, "bool": z3.Bool, "str": z3.String}
    x = types[clause.input_type]("x")
    y, enc = symbolic(clause)

    def condition(expr):
        return ThreeValuedEpistemicKernel()._ast_to_z3(
            ast.parse(expr, mode="eval").body, {"x": x}
        )

    domain = z3.And(condition(clause.input_domain), enc(clause.domain))
    outcome = enc(law)
    trigger = condition(clause.precondition)
    original = z3.Implies(trigger, outcome)
    questions = []
    pruned = 0
    seen = set()
    for tag, changed in mutations(clause.precondition):
        solver = z3.Solver()
        solver.set(timeout=800)
        solver.add(domain, z3.Xor(original, z3.Implies(condition(changed), outcome)))
        result = solver.check()
        if result == z3.unsat:
            pruned += 1
            continue
        if result != z3.sat:
            raise ValueError("input_xor_unknown")
        model = solver.model()
        a = decode(model.eval(x, model_completion=True))
        b = decode(model.eval(y, model_completion=True))
        if (a, b) in seen:
            continue
        seen.add((a, b))
        expected = z3.is_true(model.eval(original))
        q = f"For {clause.target_symbol or 'the target'} with {clause.control_factor or 'input'} {a!r}, is {clause.observable} {b!r} consistent with this requirement?"
        questions.append(
            BoundaryProbe(
                clause.clause_id, "x,y", b, expected, q, "trigger_xor:" + tag, repr(a)
            )
        )
    return questions, pruned
