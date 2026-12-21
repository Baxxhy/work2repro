"""Solve semantic input conditions before any real input is constructed."""
import ast
import z3 as z

def formula(expr,env):
    def term(n):
        if isinstance(n,ast.Constant) and type(n.value) is bool:return z.BoolVal(n.value)
        if isinstance(n,ast.Name):return env[n.id]
        if isinstance(n,ast.UnaryOp) and isinstance(n.op,ast.Not):return z.Not(term(n.operand))
        if isinstance(n,ast.BoolOp):
            return (z.And if isinstance(n.op,ast.And) else z.Or)(*[term(c) for c in n.values])
        if isinstance(n,ast.Compare) and len(n.ops)==1 and isinstance(n.ops[0],(ast.Eq,ast.NotEq)):
            return z.Xor(term(n.left),term(n.comparators[0]))==isinstance(n.ops[0],ast.NotEq)
        raise ValueError(type(n).__name__)
    return term(ast.parse(str(expr).strip(),mode='eval').body)

def compile_rule(rule):
    if not isinstance(rule['facts'],dict):raise ValueError('facts')
    env={k:z.Bool(k) for k in sorted(rule['facts'])}
    d,g,a,b=[formula(rule[key],env) for key in ('domain','guard','original','mutated')]
    return env,d,z.And(g,z.Xor(a,b))

def solve_for(*terms):
    solver=z.Solver()
    solver.set(timeout=1500)
    solver.add(*terms)
    answer=solver.check()
    if answer==z.unknown:raise TimeoutError()
    return solver.model() if answer==z.sat else None

def sufficient(compiled,values):
    env,d,diff=compiled
    if not isinstance(values,dict) or any(k not in env or type(v)!=bool for k,v in values.items()):return False
    fixed=[env[k]==v for k,v in values.items()]
    return solve_for(d,*fixed) is not None and solve_for(d,*fixed,z.Not(diff)) is None

def separate(rule):
    guess=rule.get('assignment',{})
    if not isinstance(guess,dict):guess={}
    result=dict(mutation=guess,z3=guess,model_sufficient=False)
    try:
        compiled=compile_rule(rule)
        env,d,diff=compiled
        m=solve_for(d,diff)
        if m is None:return dict(result,status='unsat')
        # Start from a real satisfying assignment. Drop each fact that isn't needed.
        witness={k:z.is_true(m.eval(t,model_completion=True)) for k,t in env.items()}
        for k in list(witness):
            smaller={s:v for s,v in witness.items() if s!=k}
            if sufficient(compiled,smaller):witness=smaller
        return dict(result,z3=witness,status='sat',model_sufficient=sufficient(compiled,guess))
    except (KeyError,TypeError,SyntaxError,ValueError,TimeoutError,z.Z3Exception) as e:
        return dict(result,status='unavailable',detail=str(e)[:100])

def confirmed(rule,readback):
    if not isinstance(readback,dict):return False
    try:
        known={k:v for k,v in readback.items() if k in rule['facts'] and type(v)==bool}
        return bool(known) and sufficient(compile_rule(rule),known)
    except (KeyError,TypeError,SyntaxError,ValueError,TimeoutError,z.Z3Exception):return False
