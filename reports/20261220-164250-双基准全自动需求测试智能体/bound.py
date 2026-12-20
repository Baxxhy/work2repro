"""Post-evaluation diagnostic only. No examples or oracle outputs go back into generation."""
from collections import defaultdict,Counter
import json,csv
extra=json.load(open('超预算-12-20.json'))
rows=list(csv.DictReader(open('任务对照-12-20.csv')))
out=[]
for ds in ['SG','TE']:
 mats=defaultdict(dict)
 for part,ver,pool in map(json.loads,open(ds+'执行-12-20.jsonl')):
  for k,r in pool.items():mats[k][ver]=r['obs']
 for k,m in sorted(mats.items()):
  good,bad=('gold',k.split('_')[-1]) if ds=='SG' else ('head','base')
  safe=[v for v in m if v!=bad]
  err=lambda vs:any(not isinstance(z,list) for v in vs for z in m[v])
  runtime=any(not isinstance(z,list) for z in m[bad])
  sep=[i for i,z in enumerate(m[bad]) if isinstance(z,list) and all(m[v][i]!=z for v in safe)]
  kind='budget' if k in extra else 'positive_error' if err([good]) else 'control_error' if err(safe) else 'observable' if sep else 'exception_only' if runtime else 'collision'
  base={r['arm']:int(r['success']) for r in rows if r['task']==k}
  if k not in extra and any(base.values()):assert kind in ('observable','exception_only')
  out.append(dict(dataset=ds,task=k,category=kind,separable_cases=','.join(map(str,sep)),**base))
 print(ds,Counter(r['category'] for r in out if r['dataset']==ds))
 print('reachable but formal failed',[r['task'] for r in out if r['dataset']==ds and r['category'] in ('observable','exception_only') and not r['formal']])
with open('可区分性诊断-12-20.csv','w') as f:
 w=csv.DictWriter(f,fieldnames=list(out[0]),lineterminator='\n');w.writeheader();w.writerows(out)
