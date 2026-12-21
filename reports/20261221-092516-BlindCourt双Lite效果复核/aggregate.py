from replay import *
import csv,collections
def key(k):
 f=L/'.work'/k;sg='__' in k
 done=(f/'done.json').exists()
 fpath=f/'evaluation.json' if done else out/(k+'.final.json')
 row=dict(ds='SG' if sg else 'TE',id=k,repo=q[k],source='original' if done else 'replay' if fpath.exists() else 'missing')
 if not fpath.exists():return row
 def scoreone(e):
  if sg:
   assert not any(v[0][0] in ['build_error','runtime_error'] for v in e.values())
   target=k.rsplit('_',1)[1]
   ok=lambda t:all(x[0]=='pass' for x in e[t])
   valid=ok('gold')
   hit=any(x[0]=='pass' and y[0]=='reject' for x,y in zip(e['gold'],e[target]))
   specific=all(ok(t) for t in e if t not in [target,'gold'])
   return dict(cases=len(e['gold']),clean=int(valid),hit=int(hit),sound=int(valid and hit),strict=int(valid and hit and specific),specific=int(specific),anyfail=int(valid and not ok(target)))
  b,h=[e[side]['final'] for side in ['base','head']]
  if any(v['collection'] or v['rc'] not in (0,1) or not v['items'] or any(a[0]=='error' for a in v['items'].values()) for v in (b,h)) or b['items'].keys()!=h['items'].keys():return dict(invalid=1)
  pairs=collections.Counter((x[0],h['items'][n][0]) for n,x in b['items'].items())
  clean=all(a[0]=='pass' for a in h['items'].values())
  hit=pairs['fail','pass']
  return dict(cases=len(b['items']),clean=int(clean),hit=int(hit>0),strict=int(clean and hit>0),f2p=hit,ff=pairs['fail','fail'],pf=pairs['pass','fail'],skips=sum(v for a,v in pairs.items() if 'skip' in a))
 row.update(scoreone(read(fpath)))
 a=(f/'acceptance.py').read_text();draft=read(f/'draft.json')['code']
 row['sha']=hashlib.sha256(a.encode()).hexdigest()
 assert row['sha']==read(f/'frozen.json')['sha256']
 row['changed']=int(a.strip()!=draft.strip())
 row['refine']=int(any(f.glob('refine-*.json')))
 row['setup']=int(any(f.glob('setup*.json')))
 rev=read(f/'review.json')
 m=rev['metrics']
 row.update(plus=m['certified_y_plus'],minus=m['certified_y_minus'],quarantine=m['quarantined_tests'],rollback=m['rollback_count'])
 row['matched']=0;row['alerts']=0
 for group in read(f/'witness-trace.json').values():
  for wid,r in group.items():
   kind=[w['kind'] for t in ['y_plus_witnesses','y_minus_witnesses'] for w in rev['partition'][t] if w['witness_id']==wid]
   vals=([v for n,v in r.items() if n.isdigit()] if sg else [('reject' if v[0]=='fail' and ('assert' in v[1].lower() or 'AssertionError' in v[1]) else v[0]) for n,v in r.get('items',{}).items() if v[0] in ('fail','pass')])
   row['matched']+=len(vals)
   row['alerts']+=sum(int((v=='pass')==(kind[0]=='y_minus')) for v in vals if v in ('pass','reject') and len(kind)==1)
 return row
if __name__=='__main__':
 with cf.ThreadPoolExecutor(14) as p:rows=list(p.map(key,q))
 save(P('.cache.json'),rows)
 print('cached')

