"""Post-hoc crossover of model-generated declarations and test oracles. No new hand-coded test or expectations."""
from generate import *
import csv,copy
rows=list(csv.DictReader(open('触发逐例-12-20.csv')))
keys=[r['task'] for r in rows if r['activation']=='hit' and r['symbol']!='hit']
assert len(keys)==1
d=json.load(open('SG_active.json'))
def swap(src,other):
 t,u=map(ast.parse,[src,other])
 def observe(t):return next(n for n in t.body if isinstance(n,ast.FunctionDef) and n.name=='observe')
 def blocks(t):return [n for n in observe(t).body if isinstance(n,ast.If) and any(isinstance(a,ast.ClassDef) for a in ast.walk(n))]
 b,c=blocks(t),blocks(u)
 assert len(b)==len(c)==1 and ast.dump(b[0].test)==ast.dump(c[0].test)
 v=observe(t).body;v[v.index(b[0])]=copy.deepcopy(c[0])
 return parse(ast.unparse(t))
for k in keys:
 x=d[k];s,a=x['symbol'],x['activation']
 x['switch_setup']=swap(s,a);x['switch_oracle']=swap(a,s)
 for n in ['switch_setup','switch_oracle']:assert x[n] not in (s,a)
dump('SG_hybrid.json',{k:d[k] for k in keys})
