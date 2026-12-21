"""Local laws for one observable at a specified input. No generated code runs here."""
import ast
import operator as op

import z3 as z


def compile_rule(source, y):
    compare = {ast.Eq: op.eq, ast.NotEq: op.ne, ast.Lt: op.lt,
               ast.LtE: op.le, ast.Gt: op.gt, ast.GtE: op.ge}
    def walk(n):
        if isinstance(n, ast.Name) and n.id == "y":
            return y
        if isinstance(n, ast.Constant) and type(n.value) in (int, float, bool, str):
            return n.value
        if isinstance(n, ast.UnaryOp):
            return {ast.Not:z.Not, ast.USub:op.neg}[type(n.op)](walk(n.operand))
        if isinstance(n, ast.BoolOp):
            return (z.And if isinstance(n.op, ast.And) else z.Or)(*[walk(v) for v in n.values])
        if isinstance(n, ast.Compare):
            items = [walk(v) for v in [n.left, *n.comparators]]
            return z.And(*[compare[type(c)](items[i], items[i+1]) for i,c in enumerate(n.ops)])
        raise ValueError("unsupported expression")
    return z.And(walk(ast.parse(source.strip(), mode="eval").body))


def value(v):
    if z.is_bool(v):
        return z.is_true(v)
    if z.is_string_value(v):
        return v.as_string()
    if z.is_int_value(v):
        return v.as_long()
    return v.numerator_as_long() / v.denominator_as_long()


def distinguish(c):
    """Seek a disagreement in each direction plus an allowed and a forbidden case."""
    try:
        y = {"int":z.Int, "real":z.Real, "str":z.String, "bool":z.Bool}[c["type"]]("y")
        law = compile_rule(c["rule"], y)
        alt = compile_rule(c["alternative"], y)
        domain = compile_rule(c.get("domain","True"), y)
        samples, directions = [], []
        for name, expr in [("original_only",z.And(law,z.Not(alt))),
                           ("changed_only",z.And(alt,z.Not(law))),
                           ("allowed",law), ("forbidden",z.Not(law))]:
            solver = z.Solver()
            solver.set(timeout=1500)
            solver.add(domain, expr)
            status = solver.check()
            if status == z.unknown:
                raise ValueError("solver unknown")
            if status == z.sat:
                v = value(solver.model().eval(y,model_completion=True))
                samples.append(v)
                directions.append(name)
        return dict(values=list(dict.fromkeys(samples)), solved=True, directions=directions,
                    different=any(s.endswith("_only") for s in directions))
    except Exception as e:
        return dict(values=[],solved=False,different=False,error=str(e)[:150])


def classify(c, v):
    if type(v) not in {"int":(int,), "real":(int,float), "bool":(bool,), "str":(str,)}.get(c.get("type"),()):
        return "unknown"
    try:
        y = {"int":z.Int, "real":z.Real, "str":z.String, "bool":z.Bool}[c["type"]]("y")
        domain = compile_rule(c.get("domain","True"),y)
        rule = compile_rule(c["rule"],y)
        s = z.Solver()
        s.set(timeout=1000)
        s.add(domain, y == v)
        if s.check()!=z.sat:
            return "unknown"
        return "allow" if z.is_true(s.model().eval(rule)) else "reject"
    except Exception:
        return "unknown"


def review(cases, responses):
    """Silence never authorizes a positive. Retain disagreements for the author."""
    accepted, disagreements = [], []
    for i,c in enumerate(cases):
        r = next((x for x in responses if x.get("i")==i),{})
        for w in r.get("witnesses",[]):
            actual = classify(c,w.get("value"))
            if w.get("verdict") not in ("allow","reject"):
                continue
            row = dict(i=i, value=w.get("value"), verdict=w["verdict"], reason=w.get("reason",""))
            if actual == w["verdict"]:
                accepted.append(row)
            elif actual!="unknown":
                disagreements.append(dict(**row,formula_says=actual))
    return accepted,disagreements
