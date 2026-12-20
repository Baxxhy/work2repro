"""Finite synthetic controls for executable predicates. These checks are not benchmark wins."""
import itertools,ast,sys,types,json
from unittest.mock import patch
from pathlib import Path as P
import te_tests,te_checked
from verifier import table
D=P(__file__).resolve().parent
rows=[]
def record(task,obs,required,actual,checked):
 rows.append(dict(task=task,observation=obs,allowed=int(required),initial=int(actual),revised=int(checked)))
def extract(fn):
 mod=ast.parse((D/fn).read_text())
 nodes=[n.test for n in ast.walk(mod) if isinstance(n,ast.Assert) and 'props' in ast.unparse(n.test)]
 assert len(nodes)==1
 return compile(ast.Expression(nodes[0]),fn,'eval')
a,b=map(extract,['sg_tests.py','sg_checked.py'])
for task,attr in [('S15','description'),('S20','title'),('S21','examples')]:
 for name in ['amount','total',None]:
  for ok in ([True,False] if name else [False]):
   expected=[7] if task=='S21' else 'Cost'
   props={name:{attr:expected if ok else None}} if name else {}
   def check(q):return eval(q,dict(props=props,expected=expected,attr=attr,alias='amount'))
   record(task,str(name)+'/'+str(ok),bool(name and ok),check(a),check(b))
def probe(task,mod,fn,call,arg):
 module=types.ModuleType(mod);setattr(module,fn,call)
 out=[]
 with patch.dict(sys.modules,{mod:module}):
  for entry in (te_tests,te_checked):
   try:entry.run(task,arg)
   except AssertionError:out.append(False)
   else:out.append(True)
 return out
for err,leak in itertools.product([False,True],repeat=2):
 def stream(*args,**kw):
  yield [0,1,2]
  if leak:yield [3,4]
  if err:raise ValueError()
 record('1232',f'raises={err} leak={leak}',err and not leak,*probe('1232','more_itertools.more','chunked',stream,[5,3,True]))
for v in [['a','b'],['b','a'],['a','a','b'],['a'],('a','b')]:
 record('0254',repr(v),isinstance(v,list) and sorted(v)==['a','b'],*probe('0254','emoji.core','distinct_emoji_lis',lambda x:v,['ab',['a','b']]))
for v in [False,True,1,'true']:
 record('0095',repr(v),v is True,*probe('0095','tljh.config','parse_value',lambda x:v,['true',True]))
assert all(r['allowed']==r['revised'] for r in rows)
table('判据代码对照-12-20.csv',rows)
print('synthetic states',len(rows),'initial disagreement',sum(r['allowed']!=r['initial'] for r in rows),'revised',0)
