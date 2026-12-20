from prepare import *
import csv,collections,statistics,hashlib
def save(name,rows):
 with open(name+'-12-21.csv','w') as h:
  w=csv.DictWriter(h,list(rows[0]),lineterminator='\n');w.writeheader();w.writerows(rows)
def te_results(pool,h):
 obs={}
 for f in ['TE双版本-12-21.jsonl','TE补验-12-21.jsonl']:
  if P(f).exists():
   for k,s,v in map(json.loads,open(f)):obs[k,s]=v[k]
 print('TE versions',len(obs))
 for k,p in pool.items():
  for a in p['variants']:
   y=[]
   for s in ['base','head']:
    rc,out=obs[k,s][a]
    assert rc in (0,1) and set(out)<=set(['pass','fail']) and len(out)==len(p['ids']),(k,s,a,rc,str(out)[:120])
    y.append(out)
   seq=[x[0]+z[0] for x,z in zip(*y)]
   if a=='Original' and seq!=[v[0] for v in h[k]]:print('TE history differs',k,seq,[v[0] for v in h[k]])
   yield k,a,[(v.endswith('p'),v=='fp',True,v) for v in seq]
def sg_results(pool,h):
 count=0
 for g,o in map(json.loads,open('SG各版本-12-21.jsonl')):
  count+=len(o)
  for k,q in o['gold'].items():
   assert k.rsplit('_',1)[0]==g
   t=k.rsplit('_',1)[-1]
   assert len(o)>2 and t in o
   for a,v in q.items():
    n=pool[k]['n'];assert all(len(item[k][a])==n for item in o.values())
    vals=[]
    for i,(u,w) in enumerate(zip(v,o[t][k][a])):
     ok=u[0]=='pass';hit=ok and w[0]=='reject'
     fail=[s for s,m in o.items() if s not in ['gold',t] and m[k][a][i][0]!='pass']
     vals.append((ok,hit,not fail,str([u,w,fail])))
    if a=='Original' and int(all(z[0] and z[2] for z in vals) and any(z[1] for z in vals))!=h[k][0]:print('SG history differs',k)
    yield k,a,vals
 print('SG total version runs',count)
def report(sets):
 sample=load('样本-12-21.json');history=load('历史核对-12-21.json');raw=[];cases=[];totals=[]
 for ds in sets:
  pool=load(ds+'-suites.json')
  for k,a,z in (te_results if ds=='TE' else sg_results)(pool,history[ds]):
   n=len(z);clean=all(x[0] for x in z);hit=any(x[1] for x in z);ctrl=all(x[2] for x in z)
   raw.append(dict(data=ds,task=k,**sample[k],arm=a,n=n,changed=int(pool[k]['variants'][a]!=pool[k]['variants']['Original']),clean=int(clean),hit=int(hit),hit_cases=sum(x[1] for x in z),bad=sum(not x[0] for x in z),controls=int(ctrl),strict=int(clean and hit and ctrl)))
   for i,(ok,det,pc,obs) in enumerate(z,1):cases.append(dict(task=k,arm=a,id=i,ok=int(ok),hit=int(det),controls=int(pc),observation=obs))
  origin={r['task']:r for r in raw if r['data']==ds and r['arm']=='Original'}
  assert set(origin)==set(pool)
  for a in ['Original','Self','Checklist','Formal']:
   rows=[r for r in raw if r['data']==ds and r['arm']==a];assert len(rows)==len(pool)
   s={key:sum(r[key] for r in rows) for key in ['n','changed','clean','hit','hit_cases','bad','controls','strict']}
   for field,pred in [('preserve',lambda r:r['strict']),('dirty',lambda r:not r['clean'] and r['hit']),('miss',lambda r:r['clean'] and not r['hit']),('other',lambda r:not r['clean'] and not r['hit'])]:
    g=[r for r in rows if pred(origin[r['task']])]
    s[field]=str(sum(r['strict'] for r in g))+'/'+str(len(g))
   totals.append(dict(data=ds,arm=a,tasks=len(rows),**s))
   print(ds,a,s)
 save('全套对照',totals);save('逐任务',raw);save('逐例',cases)
if __name__=='__main__':report(sys.argv[1:] or ['TE','SG'])
