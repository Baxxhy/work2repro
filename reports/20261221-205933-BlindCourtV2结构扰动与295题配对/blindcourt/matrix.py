"""Propositional partial specifications. All solvers run outside the project container."""
import ast
import z3 as z

def expr(s,env):
    def rec(n):
        if isinstance(n,ast.Name) and n.id in env:return env[n.id]
        if isinstance(n,ast.Constant) and type(n.value)==bool:return z.BoolVal(n.value)
        if isinstance(n,ast.UnaryOp) and isinstance(n.op,ast.Not):return z.Not(rec(n.operand))
        if isinstance(n,ast.BoolOp):
            return (z.And if isinstance(n.op,ast.And) else z.Or)(*[rec(i) for i in n.values])
        raise ValueError('unknown atom or operator')
    return rec(compile(str(s),'<formula>','eval',ast.PyCF_ONLY_AST).body)

def query(*xs):
    solver=z.Solver()
    solver.set(timeout=3000)
    solver.add(*xs)
    result=solver.check()
    if result==z.unknown:raise TimeoutError('uncertain SAT')
    return solver.model() if result==z.sat else None

def grounded(quote,text):
    return isinstance(quote,str) and bool(quote.strip()) and ' '.join(quote.split()) in ' '.join(text.split())

def anchored(s,text):
    return dict(s,rules=[r for r in s['rules'] if isinstance(r,dict) and grounded(r.get('quote'),text)])

def compile_spec(s,text):
    s=anchored(s,text)
    p,q=[{k:z.Bool(k) for k in s[side]} for side in ('P','Q')]
    if not p or not q or p.keys()&q.keys() or not s['rules']:raise ValueError('variables')
    dom=expr(s.get('dom','True'),p)
    undef=expr(s.get('undef','False'),p)
    valid=z.And(dom,z.Not(undef))
    rules=[]
    if query(valid) is None:raise ValueError('dom AND NOT undef unsatisfiable: define feasible inputs, use undef=False absent an explicit exclusion')
    for i,c in enumerate(s['rules']):
        rules.append((expr(c['pre'],p),expr(c['post'],q)))
    laws=[z.Implies(a,b) for a,b in rules]
    phi=z.And(*laws)
    if query(valid,phi) is None:raise ValueError('inconsistent')
    if query(valid,z.Not(z.Exists(list(q.values()),phi))) is not None:raise ValueError('conflicting obligations')
    return p,q,valid,rules,laws,phi

def values(model,env):
    return {k:z.is_true(model.eval(v,model_completion=True)) for k,v in env.items()}

def matrix(s,text):
    p,q,d,rules,laws,phi=compile_spec(s,text)
    rows={}; questions=[];issues=[]
    for i,(a,b) in enumerate(rules):
        witness=query(d,a,phi)
        if witness is None:
            issues.append([i,'unreachable']);continue
        others=z.And(*[x for j,x in enumerate(laws) if j!=i])
        for kind,mut in [('pre',z.Implies(z.Not(a),b)),('post',z.Implies(a,z.Not(b))),('relax',z.BoolVal(True))]:
            m=query(d,others,z.Xor(laws[i],mut))
            if m is not None:questions.append(dict(rule=i,change=kind,input=values(m,p),result=values(m,q)))
        found=False
        for key,v in p.items():
            flip=lambda f:z.substitute(f,(v,z.Not(v)))
            for name,y in q.items():
                if y not in z.z3util.get_vars(b):continue
                for sign in (True,False):
                    t=y if sign else z.Not(y)
                    if query(b,z.Not(t)) is not None:continue
                    # A free output on the other side must never count as a forced flip.
                    m=query(d,a,phi,flip(d),z.Not(flip(a)),z.Not(z.Exists(list(q.values()),z.And(flip(phi),t))))
                    if m is None:continue
                    x=values(m,p);xx=dict(x);xx[key]=not x[key]
                    pair=tuple(sorted([tuple(x.values()),tuple(xx.values())]))
                    row=rows.setdefault(pair,dict(states=[x,xx],factor=key,changes=[],covers=set()))
                    row['changes'].append(name)
                    found=True
        if not found:rows.setdefault((tuple(values(witness,p).values()),),dict(states=[values(witness,p)],factor=None,changes=[],covers=set()))
    for r in rows.values():
        r['assertions']=[];r['active']=[]
        for x in r['states']:
            bound=z.And(*[v==x[k] for k,v in p.items()])
            active=[j for j,(a,b) in enumerate(rules) if query(bound,a) is not None]
            r['active'].append(active)
            r['covers'].update(active)
            r['assertions'].append({k:t for k,v in q.items() for t in (True,False) if query(phi,bound,v!=t) is None})
        r['covers']=sorted(r['covers'])
    # Exact minimum over the generated representative candidate rows.
    pool=list(rows.values());opt=z.Optimize();opt.set(timeout=5000)
    choices=[z.FreshBool() for _ in pool]
    for j in range(len(rules)):
        group=[c for c,r in zip(choices,pool) if j in r['covers'] and r['factor']]
        if not group:group=[c for c,r in zip(choices,pool) if j in r['covers']]
        if group:opt.add(z.Or(*group))
    opt.minimize(z.Sum([z.If(c,1,0) for c in choices]) if choices else z.IntVal(0))
    if opt.check()!=z.sat:raise ValueError('matrix timeout')
    chosen=[r for c,r in zip(choices,pool) if z.is_true(opt.model().eval(c))]
    return dict(discarded=len(s["rules"])-len(rules),rows=chosen,questions=questions,issues=issues,complete=bool(chosen) and not issues)
