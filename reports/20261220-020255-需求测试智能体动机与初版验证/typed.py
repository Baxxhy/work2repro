"""Post hoc focused experiment. No benchmark labels or patches go into prompts."""
import sys,json,csv,itertools
from pathlib import Path
from z3 import Bool,Int,If,And,Or,Not,Solver,sat,unsat
from concurrent.futures import ThreadPoolExecutor
from isolated import ask
def check(sid,plan):
 rows=[]
 fields=plan['cases']
 assert isinstance(fields,list) and 1<=len(fields)<=5
 y=Bool('observed')
 if sid=='S17':
  hidden,flag,meta=Bool('private'),Int('flag'),Bool('metadata')
  expected=If(flag==-1,Not(hidden),flag==1)
  domain=And(flag>=-1,flag<=1)
  props={'public default':And(Not(hidden),flag==-1),'private default':And(hidden,flag==-1),'hide public':And(Not(hidden),flag==0),'show private':And(hidden,flag==1)}
  facts=[hidden,flag,meta,y]
 else:
  x,d,k=Int('raw'),Int('increment'),Int('excluded')
  expected=x+d!=k
  domain=And(*[And(a>=-3,a<=3) for a in [x,d,k]])
  props={'reject after transform':And(x!=k,x+d==k),'accept after transform':And(x==k,x+d!=k),'reject without transform':And(d==0,x==k),'accept without transform':And(d==0,x!=k)}
  facts=[x,d,k,y]
 chosen=[]
 def query(reason,condition):
  s=Solver();s.add(domain,condition);s.set(timeout=5000)
  result=s.check()
  if result==sat:rows.append([reason,{str(a):str(s.model().eval(a,model_completion=True)) for a in facts}])
  elif result!=unsat:rows.append(['unknown',{}])
 for i,r in enumerate(fields):
  if sid=='S17':
   h,f,a=r
   assert type(h)==bool and type(f)==int and f in [-1,0,1] and a in ['metadata','shown','hidden','skip']
   inputs=And(hidden==h,flag==f)
   accept={'metadata':y==meta,'shown':y,'hidden':Not(y),'skip':True}[a]
  else:
   v,b,n,a=r
   assert all(type(t)==int and -3<=t<=3 for t in [v,b,n]) and a in ['pass','reject','skip']
   inputs=And(x==v,d==b,k==n)
   accept={'pass':y,'reject':Not(y),'skip':True}[a]
  chosen.append(inputs)
  query(f'{i} accepts violation',And(inputs,y!=expected,accept))
  query(f'{i} rejects allowed',And(inputs,y==expected,Not(accept)))
 for name,p in props.items():
  if not any(sat_at(domain,p,t) for t in chosen):query('missing '+name,And(p,y==expected))
 return rows
def sat_at(domain,p,t):
 s=Solver();s.add(domain,p,t);return s.check()==sat
def measure(sid,p):
 try:return check(sid,p)
 except (KeyError,ValueError,TypeError,AssertionError):return [['invalid format',{}]]
schema={
'S17':"""A case is [private:boolean,repr_setting:integer,assertion:string]. -1 means omitted, 0 explicit false, 1 explicit true. Assertion is "shown" or "hidden" for whether the computed field appears in repr, "metadata" to check visibility agrees with computed field metadata from the implementation, or "skip" for smoke only.""",
'S19':"""A case is [raw,increment,excluded,assertion]. First transform a valid integer by adding increment (0 means no transform), then apply not_eq(excluded). All three integers in [-3,3]. Assertion is "pass" for successful validation, "reject" for a validation error, "skip" for construction only."""}
def run(item):
 sid,text=item
 path=Path('typed-'+sid+'.json')
 if path.exists():return
 inst='Return JSON ONLY {"cases":[...]} for 1-5 concrete tests of this requirement. Aim for discriminating boundary cases and justified assertions. '+schema[sid]
 def gen(data):
  try:return json.loads(ask('/root/.local/bin/codex','gpt-6-luna',inst,data))
  except Exception as e:return {'failure':type(e).__name__}
 p=gen(dict(requirement=text))
 result={'initial':p}
 feedback=measure(sid,p)
 for arm in (['review','formal'] if sid=='S17' else ['formal','review']):
  result[arm]=gen(dict(requirement=text,initial=p,feedback=feedback if arm=='formal' else 'Review behavior coverage, branch contrasts and assertion strength.',task='Revise the suite. Keep justified cases.'))
 path.write_text(json.dumps(result,indent=2))
def export():
 out=csv.writer(sys.stdout,lineterminator='\n')
 out.writerow(['id','arm','cases','issues'])
 for sid in schema:
  for arm,p in json.load(open('typed-'+sid+'.json')).items():
   out.writerow([sid,arm,json.dumps(p),json.dumps(measure(sid,p))])
if __name__=='__main__':
 if 'export' in sys.argv:export()
 else:
  sel=[tuple(l.split()) for l in open('../reqformal-1220-020255-formal/four.tsv')]
  req={}
  for l in open('../data/full_set.jsonl'):
   r=json.loads(l);sid=r['spec']['spec_id']
   if sid in schema and (r['instance_id'],sid) in sel:req[sid]=r['spec']['text']
  assert len(req)==2
  for item in req.items():run(item)
  export()
