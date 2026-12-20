"""Boolean decision layer. No imports from benchmark or model code execution."""
import ast,itertools,z3
from agent import parse_expr
def value(t,x):
 if isinstance(t,ast.Name):return x[t.id]
 if isinstance(t,ast.Constant):return t.value
 if isinstance(t,ast.UnaryOp):return not value(t.operand,x)
 return (all if isinstance(t.op,ast.And) else any)(value(a,x) for a in t.values)
def sym(t,x):
 if isinstance(t,ast.Name):return x[t.id]
 if isinstance(t,ast.Constant):return z3.BoolVal(t.value)
 if isinstance(t,ast.UnaryOp):return z3.Not(sym(t.operand,x))
 return (z3.And if isinstance(t.op,ast.And) else z3.Or)(*[sym(a,x) for a in t.values])
def flat(t):
 ts=t.values if isinstance(t,ast.BoolOp) and isinstance(t.op,ast.And) else [t]
 signs={}
 for a in ts:
  b=a.operand if isinstance(a,ast.UnaryOp) else a
  if not isinstance(b,ast.Name) or signs.setdefault(b.id,a==b)!=(a==b):return False
 return True
def choose(names,old,self_expr,c):
 states=[dict(zip(names,v)) for v in itertools.product([False,True],repeat=len(names))]
 def table(s):
  t=parse_expr(s,names,600)
  return tuple(value(t,v) for v in states)
 def admissible(s):return len(set(table(s)))==2
 a=table(old)
 out=dict(review=old,self=self_expr if admissible(self_expr) else old,rule=old,direct=old,formal=old)
 info=dict(status='no_evidence',fp=None,fn=None,states=len(states))
 if c['match']:
  d,g,b=[c[i] for i in 'DGB']
  if flat(parse_expr(g,names)):out['rule']=g
  if admissible(g):out['direct']=g
  x={v:z3.Bool(v) for v in names}
  def z(s):return sym(parse_expr(s,names),x)
  def witness(f):
   sol=z3.Solver();sol.set(timeout=2000);sol.add(f);r=sol.check()
   if r==z3.unknown:raise TimeoutError()
   if r==z3.unsat:return None
   return {n:z3.is_true(sol.model().eval(h,model_completion=True)) for n,h in x.items()}
  D,G,B,A=map(z,(d,g,b,old))
  pos=z3.And(D,G);neg=z3.And(D,B)
  truth=[(i and j,i and k) for i,j,k in zip(table(d),table(g),table(b))]
  ready=all(any(v[i] for v in truth) for i in (0,1)) and not any(p and n for p,n in truth)
  expected=tuple(True if p else False if n else v for (p,n),v in zip(truth,a)) if ready else a
  try:
   if witness(z3.And(pos,neg)) is not None:info['status']='conflict'
   elif witness(pos) is None or witness(neg) is None:info['status']='incomplete'
   else:
    fp=witness(z3.And(pos,z3.Not(A)));fn=witness(z3.And(neg,A))
    info.update(fp=fp,fn=fn,status='verified')
    if fp or fn:
     candidate=f'(({old}) or (({d}) and ({g}))) and not (({d}) and ({b}))'
     target=z3.And(z3.Or(A,pos),z3.Not(neg))
     for s in sorted([g,'not ('+b+')',candidate],key=len):
      if s!=candidate and witness(z3.Xor(z(s),target)) is not None:continue
      T=target if s==candidate else z(s)
      assert witness(z3.Or(z3.And(pos,z3.Not(T)),z3.And(neg,T),z3.And(z3.Not(z3.Or(pos,neg)),z3.Xor(T,A)))) is None
      out['formal']=s;info['status']='repaired';break
   assert ready==(info['status'] in ['verified','repaired'])
   assert expected==table(out['formal'])
   assert (expected!=a)==(info['status']=='repaired')
  except TimeoutError:info['status']='timeout';out['formal']=old
 info['changed']={k:table(v)!=a for k,v in out.items()}
 info['different']={k:table(v)!=table(out['formal']) for k,v in out.items()}
 return out,info
