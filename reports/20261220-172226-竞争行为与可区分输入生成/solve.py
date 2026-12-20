"""Finite semantic competition and executable witness synthesis. No target execution here."""
from compete import tree,ast
import itertools,operator,z3
GRID=list(itertools.product(range(4),repeat=2)); ALL=list(itertools.combinations(range(16),3))
CMP={ast.Eq:operator.eq,ast.NotEq:operator.ne,ast.Lt:operator.lt,ast.LtE:operator.le,ast.Gt:operator.gt,ast.GtE:operator.ge}
def formula(t,i,j,symbolic):
 def rec(x):return formula(x,i,j,symbolic)
 if isinstance(t,ast.Constant):return t.value
 if isinstance(t,ast.Name):return i if t.id=='i' else j
 if isinstance(t,ast.Compare):return CMP[type(t.ops[0])](rec(t.left),rec(t.comparators[0]))
 if isinstance(t,ast.UnaryOp):return z3.Not(rec(t.operand)) if symbolic else not rec(t.operand)
 assert isinstance(t,ast.BoolOp)
 vs=list(map(rec,t.values))
 if isinstance(t.op,ast.And):return z3.And(*vs) if symbolic else all(vs)
 return z3.Or(*vs) if symbolic else any(vs)
def satisfy(h):
 i,j=z3.Ints('i j')
 def z(t):return formula(t,i,j,True)
 def plain(t,n):return formula(t,*GRID[n],False)
 def solve(phi,check):
  s=z3.Solver();s.set(timeout=60000);s.add(0<=i,i<=3,0<=j,j<=3,phi)
  hits=set()
  while True:
   status=s.check()
   if status==z3.unsat:break
   if status!=z3.sat:raise RuntimeError(s.reason_unknown())
   m=s.model();a,b=m[i].as_long(),m[j].as_long()
   hits.add(4*a+b);s.add(z3.Or(i!=a,j!=b))
  assert hits=={n for n in range(16) if check(n)}
  return sorted(hits)
 d=tree(h['valid'])
 valid=solve(z(d),lambda n:plain(d,n));witnesses=[]
 for model in h['models']:
  a,b,sens=[tree(model[k]) for k in ('expected','alternative','sensitive')]
  phi=z3.And(z(d),z3.Xor(z(a),z(b)),z(sens))
  witnesses.append(solve(phi,lambda n:plain(d,n) and plain(a,n)!=plain(b,n) and plain(sens,n)))
 return valid,witnesses
def distance(a,b):return sum(abs(x-y) for x,y in zip(GRID[a],GRID[b]))
def diversity(t):
 axes=sum(len(set(axis)) for axis in zip(*(GRID[x] for x in t)))
 return axes,sum(distance(a,b) for a,b in itertools.combinations(t,2)),tuple(-x for x in sorted(t))
RULE=max(ALL,key=diversity)
def coverage(sel,masks):return sum(not set(sel).isdisjoint(m) for m in masks)
def greedy(valid,masks):
 t=[]
 for _ in range(3):
  t.append(max((n for n in valid if n not in t),key=lambda n:(coverage(t+[n],masks),diversity(t+[n]))))
 return tuple(sorted(t))
def optimize(valid,masks):
 # SMT set cover over the projection of all possible counterexamples.
 take=[z3.Bool('x'+str(i)) for i in range(16)]
 s=z3.Optimize();s.set(timeout=60000)
 s.add(z3.PbEq([(x,1) for x in take],3))
 for k,x in enumerate(take):
  if k not in valid:s.add(z3.Not(x))
 hits=[z3.Or(*[take[k] for k in m]) for m in masks]
 distinct=[z3.Or(*[take[k] for k in range(16) if GRID[k][axis]==n]) for axis in (0,1) for n in range(4)]
 def total(items):return sum(z3.If(b,w,0) for b,w in items)
 score=total([(x,1) for x in hits]);axes=total([(x,1) for x in distinct])
 dist=total([(z3.And(take[a],take[b]),distance(a,b)) for a,b in itertools.combinations(range(16),2)])
 lex=total([(x,1<<(15-n)) for n,x in enumerate(take)])
 s.maximize(((score*7+axes)*19+dist)*65536+lex)
 if s.check()!=z3.sat:raise RuntimeError('optimizer failed')
 model=s.model();answer=tuple(k for k,x in enumerate(take) if z3.is_true(model.eval(x)))
 expected=max(itertools.combinations(valid,3),key=lambda t:(coverage(t,masks),diversity(t)))
 assert answer==expected,(answer,expected)
 return answer
def select(h,choice):
 valid,w=satisfy(h)
 masks=sorted(set(tuple(a) for a in w if a))
 fallback=len(valid)<3
 arms=dict(self=sorted(i*4+j for i,j in choice),rule=list(RULE),valid_rule=list(RULE if fallback else max(itertools.combinations(valid,3),key=diversity)),
           greedy=list(RULE if fallback else greedy(valid,masks)),
           formal=list(RULE if fallback else optimize(valid,masks)))
 assert all(len(set(t))==len(t)==3 for t in arms.values())
 return dict(valid=valid,witnesses=w,masks=list(map(list,masks)),fallback=fallback,arms=arms,
             coverage={k:coverage(t,masks) for k,t in arms.items()})
