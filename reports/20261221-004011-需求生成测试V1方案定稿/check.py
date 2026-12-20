from pathlib import Path as P
import json,csv,collections,ast
from z3 import Bool, Solver, And, Not, sat, unsat
def read(p):return json.loads(P(p).read_text())
def save(f,v):
 with open(f+'-12-21.csv','w') as h:
  w=csv.DictWriter(h,list(v[0]),lineterminator='\n');w.writeheader();w.writerows(v)
def te():
 tasks=collections.defaultdict(list)
 for v in csv.DictReader(open('TE逐例-12-21.csv')):tasks[v['task']].append(v)
 rows=[]
 for k,t in tasks.items():
  cnt=collections.Counter(v['dir'] for v in t)
  demote=sum(v['condition_flag']=='1' and v['dir']=='ff' for v in t)
  rows.append(dict(task=k,n=len(t),pp=cnt['pp'],fp=cnt['fp'],ff=cnt['ff'],pf=cnt['pf'],conditional_review=demote,remaining_ff=cnt['ff']-demote,baseline=int(cnt['fp']>0 and not cnt['ff']+cnt['pf']),optimistic=int(cnt['fp']>0 and not cnt['pf'])))
 save('冲突覆盖上界',rows)
 print('TE',len(rows),{key:sum(r[key] for r in rows)for key in list(rows[0])[1:]})
def scan():
 indices={x['instance']:x for x in map(json.loads,open('遮蔽调用点-12-21.jsonl'))}
 raws={k:v for row in map(json.loads,open('SG遮蔽探针-12-21.jsonl'))for k,v in row['results']['1'].items()}
 neg=[];hit=[]
 for r in map(json.loads,open('含上下文调用点-12-21.jsonl')):
  origin=indices[r['instance']]
  assert r['mask']==origin['mask'] and [{k:v for k,v in x.items() if k!='context'} for x in r['calls']]==origin['calls']
  print(r['instance'],r['files'],r['errors'],collections.Counter(x['name'] for x in r['calls']))
  for c in r['calls']:
   for e in c['context']:
    if not e.startswith('pytest.raises('):continue
    neg.append(dict(name=c['name'],file=c['file'],line=c['line'],function=c['context'][-1],raises=e,kw=str(c['kw'])))
    if not e.startswith('pytest.raises(TypeError'):continue
    for k,p in raws.items():
     if k.rsplit('_',1)[0]!=r['instance'] or p['candidate'].split('.')[-1]!=c['name']:continue
     for q in p['calls']:
      if not c['kw'] or c['args'] or not all(a in q['kwargs'] and type(q['kwargs'][a]).__name__.lower()==v.lower() for a,v in c['kw'].items()):continue
      hit.append(dict(task=k,idx=q['index'],evidence_line=c['line'],types=str(c['kw']),other_keywords=','.join(sorted(set(q['kwargs'])-set(c['kw'])))))
 save('预期异常调用',neg);save('类型冲突候选',hit);print('type pattern matches',hit)
def s25():
 src=next(v['code'] for k,v in read('suites.json').items() if k.endswith('_S25'))
 test=next(x for x in ast.walk(ast.parse(src)) if isinstance(x,ast.Assert))
 print('original',ast.unparse(test))
 flag,stored,included=map(Bool,['requested','stored','included'])
 # Illustrative two-event model only. No assumption that actual rendering is reachable.
 s=Solver();s.add(Not(flag),stored==flag,included!=flag)
 assert s.check()==sat
 print('local field consistent, effect differs:',s.model())
 s.add(included==flag);assert s.check()==unsat
 print('including effect check eliminates the abstract witness')
if __name__=='__main__':te();scan();s25()
