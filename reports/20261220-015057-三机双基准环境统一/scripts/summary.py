import sys,json,csv,os
from pathlib import Path
from collections import Counter
h=sys.argv[1]
def read(p):return json.loads(Path(p).read_text())
rows={('tdd' if r['scope']=='TDD' else 'swt')+'_'+r['id']:r for r in csv.DictReader(open('matrix.csv')) if r['scope'] in ('TDD',{'local':'Lite-local','qmx':'Lite-qmx','4x3090':'Lite-3090'}[h])}
assert len(rows)==725
checks={p.stem:read(p) for folder in ['checks','rechecks'] for p in Path(folder).glob('*.json')}
latest={x['ds']+'_'+x['id']:x for x in read('latest_review.json')}
scm={p.stem.removeprefix('pytest-check-'):read(p) for p in Path('.').glob('pytest-check-*.json')}
results=[]
for key,r in rows.items():
 ds,i=key.split('_',1)
 image=scm.get(i,{}).get('new',r[h]) if ds=='tdd' else r[h]
 c=checks.get(key,{})
 ok=bool(c.get('status')=='ready' and c.get('image')==image and not c.get('cleanup') and c.get('base',[1,''])[1].strip()==r['base'])
 t=latest.get(key,{})
 status=t.get('status','pending')
 if t and t['image']!=image:status='wrong_image'
 results.append(dict(host=h,ds=ds,id=i,tag=r['tag'],image=image,base=r['base'],check=('ok' if ok else 'unresolved') if c else 'pending',status=status,src=t.get('source',''),before=t.get('before'),after=t.get('after'),targets=t.get('targets'),matches=len(t.get('matched',[])),missing=len(t.get('missing',[])),hash_before=t.get('sha',{}).get('before',''),hash_after=t.get('sha',{}).get('after','')))
for ds in ['tdd','swt']:
 subset=[r for r in results if r['ds']==ds]
 print(h,ds,dict(Counter(x['check'] for x in subset)),dict(Counter(x['status'] for x in subset)))
print('unresolved checks',[x['id'] for x in results if x['check']=='unresolved'][:6])
print('review',[(x['id'].split('-')[-1],x['before'],x['after']) for x in results if x['status'] not in ('target_transition','pending','partial_targets')][:18])
for name in ['behavior','verify','batch_watch','normalized','reverify']:
 p=Path(name+'.pid')
 if p.exists() and Path('/proc',str(int(p.read_text()))).is_dir():print(name,end=' ')
print()
with open('cases-'+h+'.csv','w') as f:
 w=csv.DictWriter(f,fieldnames=list(results[0]));w.writeheader();w.writerows(results)
