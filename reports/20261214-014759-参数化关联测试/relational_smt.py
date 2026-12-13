"""Bounded relational oracle synthesis over a finite parameter and scalar observations."""
import json
from pathlib import Path
import re
import subprocess
import sys


def solve(plan):
    try:
        child = subprocess.run([sys.executable, '-I', str(Path(__file__).resolve())],
                               input=json.dumps(plan), capture_output=True, text=True,
                               check=True, timeout=3)
        return json.loads(child.stdout)
    except (ValueError, subprocess.SubprocessError, OSError) as exc:
        return dict(status='fallback', reason=type(exc).__name__)


def analyze(plan):
    import z3
    from itertools import combinations
    from z3.z3util import get_vars

    variables = plan['variables']
    options = plan['options']
    if options == [] and '"theta"' not in json.dumps(plan['phi']):
        options = ['fixed']
    if not isinstance(options,list):
        raise ValueError('expected a list of parameter assignments')
    if not 1 <= len(variables) <= 18 or not 1 <= len(options) <= 8:
        raise ValueError('size bound')
    names = {'in': [], 'out': []}
    symbols = {'theta': z3.Int('theta')}
    for v in variables:
        name = v['name']
        if not re.fullmatch('[A-Za-z_][A-Za-z_0-9]{0,50}',name) or name in symbols:
            raise ValueError('symbol name')
        names[v['role']].append(name)
        symbols[name] = {'bool': z3.Bool, 'int': z3.Int}[v['type']](name)
    if not names['out']:
        raise ValueError('missing output')
    xs, ys = ([symbols[n] for n in names[k]] for k in ('in','out'))
    theta = symbols['theta']
    for key in plan['scope_keys']:
        if key not in names['in']:
            raise ValueError('scope key must be a pre-state or input')

    def parse(expr):
        if type(expr) is bool:
            return z3.BoolVal(expr)
        if type(expr) is int:
            return z3.IntVal(expr)
        if isinstance(expr,str):
            return symbols[expr]
        op,*args=expr
        if op=='in' and len(args)==2 and isinstance(args[1],list):
            args=[args[0],*args[1]]
        if op=='in' and args and isinstance(args[0],str) and z3.is_bool(symbols[args[0]]):
            if not all(type(a) in (int,bool) and a in (0,1) for a in args[1:]):
                raise ValueError('invalid Boolean enumeration')
            args=[args[0],*map(bool,args[1:])]
        if op in ('and','or') and not args:
            return z3.BoolVal(op=='and')
        values=[parse(a) for a in args]
        if op=='in' and len(values)>1:
            return z3.Or(*[values[0]==v for v in values[1:]])
        if op in ('and','or') and values:
            return (z3.And if op=='and' else z3.Or)(*values)
        if op=='not' and len(values)==1:
            return z3.Not(values[0])
        if op=='if' and len(values)==3:
            return z3.If(*values)
        a,b=values
        return {'=': lambda:a==b, '!=':lambda:a!=b,'>':lambda:a>b,
                '>=':lambda:a>=b,'<':lambda:a<b,'<=':lambda:a<=b,
                '+':lambda:a+b,'-':lambda:a-b,'implies':lambda:z3.Implies(a,b),
                'xor':lambda:z3.Xor(a,b)}[op]()

    domain=parse(plan['domain'])
    phi=parse(plan['phi'])
    if not z3.is_bool(domain) or not z3.is_bool(phi):
        raise ValueError('non-Boolean formula')
    if any(str(v) not in names['in'] for v in get_vars(domain)):
        raise ValueError('domain must be input only')
    forms=[z3.simplify(z3.substitute(phi,(theta,z3.IntVal(i)))) for i in range(len(options))]

    def model_for(*conditions):
        s=z3.Solver()
        s.set(timeout=350)
        s.add(*conditions)
        result=s.check()
        if result==z3.unknown:
            raise TimeoutError('unknown')
        return s.model() if result==z3.sat else None

    def value(m,v):
        x=m.eval(v,model_completion=True)
        return z3.is_true(x) if z3.is_bool(x) else x.as_long()

    def point(m,env,keys):
        return {n:value(m,env[n]) for n in keys}

    # Every legal reading must have a possible observation on each admitted probe.
    viable=z3.And(domain,*[z3.Exists(ys,f) for f in forms])
    if model_for(viable) is None:
        raise ValueError('empty common input domain')
    varies=z3.Exists(ys,z3.And(z3.Or(*forms),z3.Not(z3.And(*forms))))
    sensitive=z3.And(viable,varies)
    # Avoid vacuous assertions by requiring both a satisfying and a rejected observation.
    certain=z3.And(viable,z3.Not(varies),z3.Exists(ys,z3.Not(forms[0])))

    def fresh(i):
        return {n:z3.Const(f'p{i}_{n}',symbols[n].sort()) for n in names['in']+names['out']}

    def rename(expr,env):
        return z3.substitute(expr,*[(symbols[n],v) for n,v in env.items()])

    def diff(a,b):
        return z3.Or(*[a[n]!=b[n] for n in names['in']])

    def compile_oracle(probes):
        # Specialize inputs and eliminate shared theta by finite disjunction.
        rows=[]
        for f in forms:
            terms=[]
            for i,probe in enumerate(probes):
                env=fresh(i)
                for n,v in probe.items():
                    env[n]=z3.BoolVal(v) if type(v) is bool else z3.IntVal(v)
                terms.append(rename(f,env))
            rows.append(z3.And(*terms))
        result=z3.simplify(z3.Or(*rows))
        return dict(inputs=probes,expression=result.sexpr(),python=python_expr(result,names['out']))

    sensitive_model=model_for(sensitive)
    near=None
    distance=None
    if sensitive_model is not None and xs:
        adjacent=fresh('boundary')
        delta=z3.Sum(*[z3.If(x==adjacent[str(x)],0,1) if z3.is_bool(x)
                       else z3.Abs(x-adjacent[str(x)]) for x in xs])
        for limit in (1,2,4):
            near=model_for(certain,rename(sensitive,adjacent),delta<=limit)
            if near is not None:
                distance=value(near,delta)
                break
    if near is None:
        near=model_for(certain)
    result=dict(status='solved',sensitive=sensitive_model is not None,
                certain=compile_oracle([point(near,symbols,names['in'])]) if near is not None else None,
                distance=distance,relation=None,search=[])
    if sensitive_model is None or not xs or not plan['shared']:
        return result
    # k never needs to exceed the finite number of possible interpretations.
    for k in range(2,min(4,len(forms))+1):
        envs=[fresh(i) for i in range(k)]
        matrix=[[rename(f,env) for f in forms] for env in envs]
        conditions=[rename(sensitive,env) for env in envs]
        conditions.extend(diff(a,b) for a,b in combinations(envs,2))
        conditions.extend(env[key]==envs[0][key] for env in envs[1:] for key in plan['scope_keys'])
        conditions.extend(z3.Or(*row) for row in matrix)
        conditions.extend(z3.Not(z3.And(*column)) for column in zip(*matrix))
        m=model_for(*conditions)
        result['search'].append(dict(k=k,sat=m is not None))
        if m is not None:
            probes=[point(m,e,names['in']) for e in envs]
            result['relation']=compile_oracle(probes)
            result['counterexample']=[point(m,e,names['out']) for e in envs]
            result['compatible_options']=[[j for j,f in enumerate(row) if value(m,f)] for row in matrix]
            break
    return result


def python_expr(expr,outputs):
    """Compile solver terms to closed Python expressions over observations only."""
    import z3
    if z3.is_true(expr) or z3.is_false(expr):
        return str(z3.is_true(expr))
    if z3.is_int_value(expr):
        return str(expr.as_long())
    if z3.is_const(expr):
        match=re.fullmatch(r'p([0-9]+)_(.+)',str(expr))
        if not match or match[2] not in outputs:
            raise ValueError('free input or parameter')
        return f"observations[{int(match[1])}][{match[2]!r}]"
    args=[python_expr(x,outputs) for x in expr.children()]
    op=str(expr.decl().name())
    if op=='not':
        return f'(not {args[0]})'
    if op=='ite' or op=='if':
        return f'({args[1]} if {args[0]} else {args[2]})'
    if op=='-' and len(args)==1:
        return f'(-{args[0]})'
    token={'=':'==','distinct':'!=','and':'and','or':'or','xor':'!=',
           '<':'<','>':'>','<=':'<=','>=':'>=','+':'+','-':'-','*':'*'}[op]
    return '('+(' '+token+' ').join(args)+')'


if __name__=='__main__':
    import resource
    resource.setrlimit(resource.RLIMIT_AS,(768*1024**2,768*1024**2))
    try:
        answer=analyze(json.load(sys.stdin))
    except Exception as exc:
        answer=dict(status='fallback',reason=type(exc).__name__+' '+str(exc)[:100])
    print(json.dumps(answer))
