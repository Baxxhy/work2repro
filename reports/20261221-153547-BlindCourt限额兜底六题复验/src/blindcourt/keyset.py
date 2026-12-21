"""Exact projection for predicates observing only literal mapping keys."""

import ast


def keyset_solver(clause):
    import z3

    keys = {}

    def translate(n):
        if isinstance(n, ast.Constant) and type(n.value) is bool:
            return z3.BoolVal(n.value)
        if isinstance(n, ast.BoolOp):
            join = z3.And if isinstance(n.op, ast.And) else z3.Or
            return join(*(translate(t) for t in n.values))
        if isinstance(n, ast.UnaryOp) and isinstance(n.op, ast.Not):
            return z3.Not(translate(n.operand))
        if isinstance(n, ast.Call) and ast.unparse(n) == "isinstance(y, dict)":
            return z3.BoolVal(True)
        if (
            isinstance(n, ast.Compare)
            and len(n.ops) == 1
            and isinstance(n.left, ast.Constant)
            and type(n.left.value) is str
            and ast.unparse(n.comparators[0]) in ("y", "y.keys()")
        ):
            k = n.left.value
            var = keys.setdefault(k, z3.Bool("key_" + k.encode().hex()))
            if isinstance(n.ops[0], ast.In):
                return var
            if isinstance(n.ops[0], ast.NotIn):
                return z3.Not(var)
        raise ValueError("not a dictionary-key predicate")

    def encode(text):
        return translate(ast.parse(text, mode="eval").body)

    def materialize(model):
        return {
            k: None
            for k, v in sorted(keys.items())
            if z3.is_true(model.eval(v, model_completion=True))
        }

    return materialize, encode


def literal_alignment(clause):
    """Suggest exact spellings only for uniquely quoted, whitespace-shifted dictionary keys."""
    import re

    if clause.value_type not in ("dict", "object"):
        return {}
    quoted = set(re.findall(r"""['"\x60]([^'"\x60\n]+)['"\x60]""", clause.quote))
    corrected = {}
    for key in ("necessary_predicate", "relational_law", "sufficient_predicate"):
        source = getattr(clause, key)
        if not source:
            continue
        try:
            tree = ast.parse(source, mode="eval")
        except SyntaxError:
            continue
        changed = False
        for n in ast.walk(tree):
            if (
                not isinstance(n, ast.Compare)
                or not isinstance(n.left, ast.Constant)
                or type(n.left.value) is not str
            ):
                continue
            if not isinstance(n.ops[0], (ast.In, ast.NotIn)) or ast.unparse(
                n.comparators[0]
            ) not in ("y", "y.keys()"):
                continue
            k = n.left.value
            candidates = [t for t in quoted if t.strip() == k.strip()]
            if k not in quoted and len(candidates) == 1:
                n.left.value = candidates[0]
                changed = True
        if changed:
            corrected[key] = ast.unparse(tree)
    return corrected
