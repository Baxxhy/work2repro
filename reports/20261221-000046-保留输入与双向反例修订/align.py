"""Translate original AST, check symmetric difference, independently check concrete witnesses."""
from prepare import *
import z3 as Z,operator as op
def ok(v,msg='outside DSL'):
 if not v:raise ValueError(msg)
def expr(s):
 ok(type(s)==str and len(s)<1000)
 n=ast.parse(s,mode='eval').body;ok(len(list(ast.walk(n)))<130);return n
def norm(n):return ast.dump(n)
class Project(ast.NodeTransformer):
 def __init__(self,m):
  self.table={};self.used=set()
  for name,source in m.items():
   t=expr(source);ok(name in ['y','z','w'] and isinstance(t,(ast.Name,ast.Attribute,ast.Subscript,ast.Call)),'invalid observable')
   self.table[norm(t)]=name
 def visit(self,x):
  n=self.table.get(norm(x))
  if n:
   self.used.add(n);return ast.Name(id=n,ctx=ast.Load())
  if isinstance(x,ast.Name):raise ValueError('unbound name')
  return super().visit(x)
def project(src,m):
 t=ast.parse(src)
 a=[n for n in ast.walk(t) if isinstance(n,(ast.Assert,ast.With)) and n.lineno==m['line']]
 ok(len(a)==1,'source line');a=a[0]
 p=Project(m['vars'])
 if isinstance(a,ast.With):
  call=a.items[0].context_expr
  ok(isinstance(call,ast.Call) and ast.unparse(call.func)=='pytest.raises' and len(call.args)==1 and not call.keywords and m['vars']=={'y':'raised'} and m['sorts']=={'y':'bool'},'raises shape')
  phi=expr('y')
 else:
  phi=p.visit(a.test);ok(p.used==set(m['vars']),'missing observation')
 return phi
def run(t,env,sym):
 def rec(x):return run(x,env,sym)
 if isinstance(t,ast.Name):return env[t.id]
 if isinstance(t,ast.Constant):
  ok(type(t.value) in [bool,int,float,str]);return t.value
 if isinstance(t,(ast.List,ast.Set,ast.Tuple)):
  a=ast.literal_eval(t);ok(all(type(e) in (str,int,float,bool) for e in a));return a
 if isinstance(t,ast.BoolOp):
  a=[rec(x) for x in t.values];conj=isinstance(t.op,ast.And)
  if sym:return (Z.And if conj else Z.Or)(*[truth(x) for x in a])
  return (all if conj else any)(a)
 if isinstance(t,ast.UnaryOp):
  a=rec(t.operand)
  if isinstance(t.op,ast.Not):return Z.Not(truth(a)) if sym else not a
  if isinstance(t.op,ast.USub):return -a
 if isinstance(t,ast.Compare):
  a=rec(t.left);arr=[]
  for o,x in zip(t.ops,t.comparators):
   b=rec(x)
   if isinstance(o,(ast.In,ast.NotIn)):
    if sym and Z.is_string(b):v=Z.Contains(b,a)
    elif sym and isinstance(b,(list,set,tuple)):v=Z.Or(*[a==j for j in b])
    elif sym and isinstance(b,Vec):v=b.contains(a)
    else:v=a in b
    if isinstance(o,ast.NotIn):v=Z.Not(v) if sym else not v
   elif isinstance(o,(ast.Is,ast.IsNot)):
    ok(type(b)==bool and (not sym or Z.is_bool(a)))
    v=(a==b if sym else a is b)
    if isinstance(o,ast.IsNot):v=Z.Not(v) if sym else not v
   else:
    fn={ast.Eq:op.eq,ast.NotEq:op.ne,ast.Gt:op.gt,ast.GtE:op.ge,ast.Lt:op.lt,ast.LtE:op.le}[type(o)]
    if sym and (isinstance(a,Vec) or isinstance(b,Vec)):
     ok(fn in (op.eq,op.ne));v=a.same(b) if isinstance(a,Vec) else b.same(a)
     if fn==op.ne:v=Z.Not(v)
    else:
     v=fn(a,b)
     if sym and (Z.is_expr(a) or Z.is_expr(b)):ok(Z.is_bool(v),'incompatible sorts')
   arr.append(v);a=b
  return Z.And(*arr) if sym else all(arr)
 if isinstance(t,ast.Call) and not t.keywords and len(t.args)==1:
  x=rec(t.args[0]);f=t.func
  if isinstance(f,ast.Name) and f.id=='len':
   if isinstance(x,Vec):return x.size
   return Z.Length(x) if sym and Z.is_string(x) else len(x)
  if isinstance(f,ast.Attribute) and f.attr in ('startswith','endswith'):
   a=rec(f.value)
   if not sym:return getattr(a,f.attr)(x)
   return (Z.PrefixOf if f.attr=='startswith' else Z.SuffixOf)(x,a)
 raise ValueError('unsupported expression')
def truth(x):
 if isinstance(x,Vec):return x.size!=0
 if Z.is_bool(x) or type(x)==bool:return x
 if Z.is_string(x):return Z.Length(x)>0
 if Z.is_arith(x):return x!=0
 if not Z.is_expr(x):return bool(x)
 raise ValueError('truth')
class Vec:
 def __init__(self,k,st,limits):
  self.st=st;self.size=Z.Int(k+'_len');self.a=[Z.String(k+str(i)) for i in range(5)]
  limits.extend([self.size>=0,self.size<=5])
  if st=='setstr':limits.append(Z.Distinct(*self.a))
 def contains(self,x):return Z.Or(*[Z.And(self.size>i,a==x) for i,a in enumerate(self.a)])
 def same(self,b):
  ok(type(b)==(list if self.st=='strings' else set) and all(type(a)==str for a in b) and len(b)<=5)
  return Z.And(self.size==len(b),*[self.contains(x) if self.st=='setstr' else self.a[i]==x for i,x in enumerate(b)])
def val(model,x):
 if isinstance(x,Vec):
  a=[val(model,v) for v in x.a[:val(model,x.size)]]
  return set(a) if x.st=='setstr' else a
 v=model.eval(x,model_completion=True)
 if Z.is_bool(v):return Z.is_true(v)
 if Z.is_string(v):return v.as_string()
 if Z.is_int_value(v):return v.as_long()
 return v.numerator_as_long()/v.denominator_as_long()
def check(r,m):
 ok(6<=len(m['quote'])<=200 and ' '.join(m['quote'].split()) in ' '.join(r['text'].split()),'quote')
 ok(isinstance(m['when'],str) and m['when'].strip() and set(m['vars'])==set(m['sorts']) and m['vars'],'schema')
 phi=project(r['code'],m);req=expr(m['req']);limits=[];env={}
 for k,s in m['sorts'].items():
  s=s.split(' (')[0]
  env[k]=Vec(k,s,limits) if s in ['strings','setstr'] else dict(int=Z.Int,real=Z.Real,bool=Z.Bool,str=Z.String)[s](k)
 a=truth(run(phi,env,True));b=truth(run(req,env,True))
 def solve(f):
  z=Z.Solver();z.set(timeout=950);z.add(*limits,f);res=z.check()
  return (str(res),z.model() if res==Z.sat else None)
 ok(solve(b)[0]=='sat','infeasible requirement')
 ok(solve(Z.Not(b))[0]=='sat','unconstrained requirement')
 d=dict(line=m['line'],phi=ast.unparse(phi),req=m['req'],witnesses=[])
 for label,f in [('over',Z.And(b,Z.Not(a))),('under',Z.And(a,Z.Not(b)))]:
  state,model=solve(f);d[label]=state
  if state!='sat':continue
  e={k:val(model,x) for k,x in env.items()}
  pair=(bool(run(phi,e,False)),bool(run(req,e,False)))
  ok(pair==((False,True) if label=='over' else (True,False)),'concrete replay')
  d['witnesses'].append(dict(line=m['line'],direction=label,observations={m['vars'][k]:sorted(x) if type(x)==set else x for k,x in e.items()},assert_accepts=pair[0],req_accepts=pair[1]))
 return d
def solveall(k,r,answer):
 try:
  q=parse(answer);models=q['models'];ok(isinstance(models,list))
 except Exception:return dict(parse=False,checks=[],feedback=[])
 checks=[];feedback=[]
 for m in models[:12]:
  try:d=check(r,m)
  except Exception as e:d=dict(line=m.get('line') if isinstance(m,dict) else None,error=type(e).__name__+' '+str(e)[:90])
  checks.append(d);feedback.extend(d.get('witnesses',[]))
 return dict(parse=True,checks=checks,feedback=feedback)
if __name__=='__main__':
 for k,r in db.items():
  p=P('.calls')/k/'audit.json'
  if p.exists():
   rec=solveall(k,r,load(p)['answer'])
   print(k,rec['parse'],len(rec['checks']),len(rec['feedback']),[d.get('error') for d in rec['checks'] if 'error' in d][:3])
