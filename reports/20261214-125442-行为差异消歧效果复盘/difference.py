"""Compare bounded formula trees in a disposable worker. Never evaluate model code."""
import json
import operator
import re
import subprocess
import sys
from itertools import combinations
from pathlib import Path


def solve(problem):
    try:
        proc = subprocess.run([sys.executable, '-I', str(Path(__file__).resolve())],
                              input=json.dumps(problem), capture_output=True, text=True,
                              timeout=3, check=True)
        return json.loads(proc.stdout)
    except (subprocess.SubprocessError, ValueError, OSError) as exc:
        return {'status': 'fallback', 'reason': type(exc).__name__}


def analyze(problem):
    import z3
    plan = problem['plan']
    sorts = {'bool': z3.Bool, 'int': z3.Int, 'real': z3.Real}
    variables = plan['variables']
    if not 1 <= len(variables) <= 24:
        raise ValueError('variable count')
    symbols = {}
    outputs = []
    for item in variables:
        name = item['name']
        if not re.fullmatch('[A-Za-z_][A-Za-z_0-9]{0,60}', name) or name in symbols:
            raise ValueError('invalid symbol')
        symbols[name] = sorts[item['type']](name)
        if item['role'] == 'out':
            outputs.append(symbols[name])
        elif item['role'] != 'in':
            raise ValueError('role')
    if not outputs:
        raise ValueError('missing observation')
    binary = {'=': operator.eq, '!=': operator.ne, '>': operator.gt, '<': operator.lt,
              '<=': operator.le, '>=': operator.ge, '+': operator.add, '-': operator.sub,
              'implies': z3.Implies, 'xor': z3.Xor}

    def parse(tree):
        if isinstance(tree, str):
            return symbols[tree]
        if type(tree) is bool:
            return z3.BoolVal(tree)
        if type(tree) is int:
            return z3.IntVal(tree)
        if type(tree) is float:
            return z3.RealVal(str(tree))
        op, *args = tree
        vals = [parse(v) for v in args]
        if op in ('and','or') and vals:
            return (z3.And if op == 'and' else z3.Or)(*vals)
        if op == 'not' and len(vals) == 1:
            return z3.Not(vals[0])
        if op == 'if' and len(vals) == 3:
            return z3.If(*vals)
        return binary[op](*vals)

    def formula(tree):
        value = parse(tree)
        if not z3.is_bool(value):
            raise ValueError('expected boolean')
        return value

    def check(*terms):
        solver = z3.Solver()
        solver.set(timeout=4000)  # diagnostic replay only
        solver.add(*terms)
        answer = solver.check()
        if answer == z3.unknown:
            raise TimeoutError('unknown')
        if answer == z3.unsat:
            return None
        return solver.model()

    def valuation(model, terms=()):
        return {k: str(model.eval(v, model_completion=True)) for k,v in symbols.items()
                if not terms or k in terms}

    domain = formula(plan['domain'])
    out_names = {str(y) for y in outputs}
    from z3.z3util import get_vars
    if any(str(y) in out_names for y in get_vars(domain)):
        raise ValueError('domain contains outputs')
    common = formula(plan['common'])
    candidates = plan['candidates']
    if not 1 <= len(candidates) <= 3:
        raise ValueError('candidate count')
    forms = [z3.And(common,formula(c['constraint'])) for c in candidates]
    if any(check(domain, f) is None for f in forms):
        raise ValueError('inconsistent candidate')
    comparisons = []
    for i,j in combinations(range(len(forms)),2):
        m = check(domain,z3.Xor(forms[i],forms[j]))
        entry = {'pair':[i,j], 'equivalent':m is None}
        if m is not None:
            entry['witness'] = valuation(m)
            entry['accepts'] = [z3.is_true(m.eval(forms[k], model_completion=True)) for k in (i,j)]
        comparisons.append(entry)

    evidence = []
    ignored = []
    for row in problem['evidence'][:10]:
        try:
            text = problem['sources'][row['source']]
            quote = row['quote']
            if not quote.strip() or quote not in text:
                raise ValueError('missing quote')
            constraint = formula(row['constraint'])
            if not any(str(v) in out_names for v in get_vars(constraint)):
                ignored.append('input-only fact cannot specify an outcome')
                continue
            evidence.append((row,constraint))
        except (ValueError,KeyError,TypeError,z3.Z3Exception,IndexError):
            ignored.append('invalid evidence')
    # A signal from one interpretation is insufficient. Require a realizable
    # input for which every outcome of this interpretation contradicts evidence.
    facts = z3.And(*[v for _,v in evidence])
    if check(domain,common,facts) is None:
        raise ValueError('conflicting evidence')
    feasible = z3.Exists(outputs,z3.And(common,facts))
    if evidence and check(domain,z3.Exists(outputs,common),z3.Not(feasible)) is not None:
        raise ValueError('evidence removes a feasible input')
    inputs = set(symbols)-out_names
    removed = []
    kept = []
    for i,f in enumerate(forms):
        m = check(domain,feasible,z3.Not(z3.Exists(outputs,z3.And(f,facts)))) if evidence else None
        if m is None:
            kept.append(i)
            continue
        fixed = [symbols[n]==m.eval(symbols[n],model_completion=True) for n in inputs]
        needed = list(evidence)
        for pair in evidence:
            trial = [p for p in needed if p is not pair]
            if check(domain,*fixed,f,*[v for _,v in trial]) is None:
                needed = trial
        removed.append({'index':i,'input':valuation(m,inputs) if inputs else {},
                        'sources':[r for r,_ in needed]})
    if not kept:
        raise ValueError('no viable interpretation')
    envelope = z3.And(domain,facts,z3.Or(*[forms[i] for i in kept]))
    confirmed = []
    for item in plan.get('properties',[])[:12]:
        if check(envelope,z3.Not(formula(item['constraint']))) is None:
            confirmed.append(item)
    remaining = []
    for i,j in combinations(kept,2):
        m = check(domain,facts,z3.Xor(forms[i],forms[j]))
        if m is not None:
            remaining.append({'pair':[i,j],'witness':valuation(m)})
    return dict(status='solved',comparisons=comparisons,kept=kept,removed=removed,
                grounded=[r for r,_ in evidence],ignored=ignored,
                unresolved=remaining,entailed=confirmed)


if __name__ == '__main__':
    import resource
    resource.setrlimit(resource.RLIMIT_AS,(768*1024**2,768*1024**2))
    try:
        result=analyze(json.load(sys.stdin))
    except Exception as error:
        result={'status':'fallback','reason':type(error).__name__+' '+str(error)[:120]}
    print(json.dumps(result))
