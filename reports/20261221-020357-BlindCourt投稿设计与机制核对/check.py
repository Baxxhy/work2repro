import json,sys,csv,collections,hashlib
from pathlib import Path as P
root=P(sys.argv[1])
def load(p):return json.loads(p.read_text())
rows=[]
for k,repo in load(root/'queue.json').items():
 f=root/'.work'/k
 if not (f/'done.json').exists():continue
 d=load(f/'done.json')
 if d['completed']>'2026-12-21 02:03:57':continue
 a=load(f/'review.json')
 m=d['metrics']
 sg='__' in k
 hits=dec=issues=0
 for h,run in load(f/'witness-trace.json').items():
  for wid,r in run.items():
   vals=([v for n,v in r.items() if n.isdigit()] if sg else [('reject' if v[0]=='fail' and ('assert' in v[1].lower() or 'AssertionError' in v[1]) else v[0]) for n,v in r.get('items',{}).items() if v[0] in ('fail','pass')])
   hits+=len(vals)
   for v in vals:
    if v in ('pass','reject'):
     dec+=1
     ks=[w['kind'] for t in ['y_plus_witnesses','y_minus_witnesses'] for w in a['partition'][t] if w['witness_id']==wid]
     if len(ks)==1: issues+=int((v=='pass')==(ks[0]=='y_minus'))
 assert hashlib.sha256((f/'acceptance.py').read_bytes()).hexdigest()==d['accepted_sha']
 rows.append(dict(ds='SG' if sg else 'TE',task=k,repo=repo,done=d['completed'],cases=d['cases'],plus=m['certified_y_plus'],minus=m['certified_y_minus'],rejected=m['rejected_bogus_witnesses'],hits=hits,decidable=dec,issues=issues,refine=int(any(f.glob('refine-*.json'))),changed=int((f/'acceptance.py').read_text().strip()!=load(f/'draft.json')['code'].strip()),quarantine=m['quarantined_tests'],rollback=m['rollback_count']))
with open('逐题核对-12-21.csv','w') as f:
 w=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator='\n')
 w.writeheader();w.writerows(rows)
for ds in ('SG','TE','ALL'):
 r=[x for x in rows if ds in ('ALL',x['ds'])]
 print(ds,len(r),collections.Counter(x['repo'] for x in r))
 print('certified',sum(bool(x['plus']+x['minus']) for x in r))
 for col in list(r[0])[4:]:print(col,sum(bool(x[col]) for x in r),sum(x[col] for x in r))
for x in rows:
 if x['hits'] or x['issues']:print(x['task'],x['hits'],x['decidable'],x['issues'],x['refine'])
