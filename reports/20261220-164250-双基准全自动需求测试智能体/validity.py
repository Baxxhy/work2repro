"""Is an inferred constraint supported on actual correct-version outcomes? Analysis only."""
import json,csv,collections
from agent import validate,parse_expr
from logic import value
R=json.load(open('生成记录-12-20.json'))
Q=json.load(open('断言决策-12-20.json'))
extra=json.load(open('超预算-12-20.json'))
rows=[]
for ds in ('SG','TE'):
 for _,v,pack in map(json.loads,open(ds+'执行-12-20.jsonl')):
  if v not in ('gold','head'):continue
  for k,item in pack.items():
   _,obs=validate(R[k]['source'])
   for i,(n,(names,_)) in enumerate(obs.items()):
    x=item['obs'][i];c=R[k]['contracts'][n];j=Q[k]['checks'][n];state=j['status']
    if not isinstance(x,list):label='error'
    else:
     m=dict(zip(names,map(bool,x)))
     d,g,b=[value(parse_expr(c[f],names),m) for f in 'DGB']
     label='outside' if not d else 'conflict' if g and b else 'allowed' if g else 'forbidden' if b else 'unknown'
    rows.append(dict(dataset=ds,task=k,case=i,budget=int(k not in extra),status=state,label=label,review=item['review'][i],formal=item['formal'][i]))
with open('正确版约束复核-12-20.csv','w') as f:
 w=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator='\n');w.writeheader();w.writerows(rows)
for ds in ['SG','TE']:
 a=[r for r in rows if r['budget'] and r['dataset']==ds and r['status'] in ['verified','repaired']]
 print(ds,'solver eligible',len(a),dict(collections.Counter(r['label'] for r in a)))
 print('real good version rejected by B',sorted(set(r['task'] for r in a if r['label']=='forbidden')))
 print('references changed',dict(collections.Counter((r['review'],r['formal']) for r in a if r['review']!=r['formal'])))
