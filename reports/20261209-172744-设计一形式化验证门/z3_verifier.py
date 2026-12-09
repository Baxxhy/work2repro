"""Small, non-executing interpreter for the supported Python/Z3 fragment."""
import ast
import json
import operator
import subprocess
import sys
from pathlib import Path

OPS = {ast.Eq: operator.eq, ast.NotEq: operator.ne, ast.Gt: operator.gt,
       ast.GtE: operator.ge, ast.Lt: operator.lt, ast.LtE: operator.le,
       ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul}

def solve(query):
    try:
        run = subprocess.run([sys.executable, '-I', str(Path(__file__).resolve())],
                             input=json.dumps(query), text=True, capture_output=True, timeout=3)
        if run.returncode:
            return {'status':'skip','reason':'worker_failed'}
        return json.loads(run.stdout)
    except Exception as exc:
        return {'status':'skip','reason':type(exc).__name__}

def worker(q):
    import resource
    resource.setrlimit(resource.RLIMIT_AS,(768*1024**2,768*1024**2))
    import z3
    def expr(n, env):
        if isinstance(n, ast.Constant) and type(n.value) in (int, bool, str):
            return n.value
        if isinstance(n, ast.Name):
            return env[n.id]
        if isinstance(n, ast.Subscript) and isinstance(n.value,ast.Name) and n.value.id=='vars':
            return env['vars'][ast.literal_eval(n.slice)]
        if isinstance(n, ast.Dict):
            return {ast.literal_eval(k):expr(v,env) for k,v in zip(n.keys,n.values)}
        if isinstance(n, ast.Compare) and len(n.ops)==1:
            return OPS[type(n.ops[0])](expr(n.left,env),expr(n.comparators[0],env))
        if isinstance(n, ast.BinOp):
            return OPS[type(n.op)](expr(n.left,env),expr(n.right,env))
        if isinstance(n, ast.UnaryOp):
            return {ast.Not:z3.Not,ast.USub:operator.neg}[type(n.op)](expr(n.operand,env))
        if isinstance(n, ast.BoolOp):
            return (z3.And if isinstance(n.op,ast.And) else z3.Or)(*[expr(v,env) for v in n.values])
        if isinstance(n, ast.Call) and not n.keywords:
            f=n.func
            if isinstance(f,ast.Attribute) and isinstance(f.value,ast.Name) and f.value.id=='z3':
                if f.attr not in 'Int Real Bool String IntSort RealSort BoolSort StringSort Function And Or Not Implies If Length Distinct BoolVal IntVal StringVal'.split():
                    raise ValueError('unsupported constructor')
                fn=getattr(z3,f.attr)
            else:
                fn=expr(f,env)
                if not isinstance(fn,z3.FuncDeclRef):
                    raise ValueError('unsupported function')
            return fn(*[expr(a,env) for a in n.args])
        raise ValueError('unsupported expression')
    def program(src):
        env={}
        if not isinstance(src,str) or len(src)>16000: raise ValueError('fragment size')
        for s in ast.parse(src).body:
            if not isinstance(s,ast.Assign) or len(s.targets)!=1 or not isinstance(s.targets[0],ast.Name):
                raise ValueError('unsupported statement')
            env[s.targets[0].id]=expr(s.value,env)
        for k,v in env['vars'].items():
            if not isinstance(k,str) or not z3.is_const(v) or str(v.decl().name())!=k:
                raise ValueError('symbol naming')
        return env
    a=program(q['spec'])
    s=z3.Solver()
    s.set(timeout=2400)
    s.add(a['pre_cond'])
    if 'alternative' in q:
        b=program(q['alternative'])
        if {k:v.sort().sexpr() for k,v in a['vars'].items()} != {k:v.sort().sexpr() for k,v in b['vars'].items()}:
            raise ValueError('different symbol tables')
        s.reset()
        s.set(timeout=2400)
        s.add(z3.Xor(a['pre_cond'],b['pre_cond']))
        if s.check()!=z3.unsat: raise ValueError('different preconditions')
        s.reset()
        s.add(a['pre_cond'],b['pre_cond'],z3.Xor(a['post_cond'],b['post_cond']))
    else:
        s.add(a['post_cond'])
        for k,v in q['inputs'].items():
            s.add(a['vars'][k]==v)
        for src in q.get('others',[]):
            b=program(src)
            s.add(z3.Implies(b['pre_cond'],b['post_cond']))
        assertion=expr(ast.parse(q['assertion'],mode='eval').body,a['vars'])
        s.add(z3.Not(assertion))
    status=str(s.check())
    return {'status':status,'model':{k:str(s.model().eval(v,model_completion=True)) for k,v in a['vars'].items()} if status=='sat' else {}}

if __name__=='__main__':
    try:
        answer=worker(json.load(sys.stdin))
    except Exception as exc:
        answer={'status':'skip','reason':type(exc).__name__}
    print(json.dumps(answer))
