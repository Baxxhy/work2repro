import json,csv,hashlib,collections,ast
from pathlib import Path
def read(f):return json.loads(Path(f).read_text())
def lines(f):return list(map(json.loads,open(f+'-12-20.jsonl')))
def save(f,rows):
 with open(f+'-12-20.csv','w') as h:
  w=csv.DictWriter(h,fieldnames=list(rows[0]),lineterminator='\n');w.writeheader();w.writerows(rows)
def states(f):
 db={}
 for g,s,items in lines(f):
  for k,v in items.items():
   assert s not in db.setdefault(k,{})
   db[k][s]=v
 return db
def select(worlds,ids,trim=False):
 pos=[v for w,v in worlds.items() if w.startswith('p')]
 neg=[v for w,v in worlds.items() if w.startswith('n')]
 ok=[i for i in ids if all(w[i]=='pass' for w in pos)]
 killed=all(any(w[i]=='reject' for i in ok) for w in neg)
 return ok if killed and (trim or ok==ids) else []
def evaluate(real,k,a,ids):
 t=k.rsplit('_',1)[1]
 controls=set(real)-{t,'gold'}
 assert len(controls)>0
 ok=bool(ids) and all(real['gold'][a][i]=='pass' for i in ids)
 hit=any(real['gold'][a][i]=='pass' and real[t][a][i]=='reject' for i in ids)
 risk=sum(any(real[c][a][i]!='pass' for i in ids) for c in controls)
 return dict(correct=int(ok),hit=int(hit),affected=risk,joint=int(ok and hit and not risk))
def run():
 for pre in ['候选','修复','评测']:
  for l in Path(pre+'冻结-12-20.txt').read_text().splitlines():
   if l.startswith('#'):continue
   h,f=l.split('  ');assert hashlib.sha256(Path(f).read_bytes()).hexdigest()==h
 data=read('SG_isolated.json');db=states('真实评测');old=states('SG独立执行')
 assert len(data)==len(db)==8 and len(lines('真实评测'))==32
 assert sum(map(len,db.values()))==75
 proxies={s:dict(lines(s)) for s in ['原位初验','原位复验','修订代理复验','原位诊断']}
 raw=[];diag=[];checks=[];suites=[];selection=[];items=[]
 for k,arms in data.items():
  g=k.rsplit('_',1)[0];t=k.rsplit('_',1)[1]
  assert set(db[k])==set(old[k])
  for a,p in arms.items():
   ids=p['cases'];assert ids==arms['Dual']['cases'] and len(ids)==4
   compile(p['code'],'suite','exec')
   for state,v in db[k].items():
    assert set(v[a])==set(ids)
    if a in ('Dual','Adapter'):assert v[a]==old[k][state][a]
   for i in ids:
    ctrl=sum(d[a][i]!='pass' for s,d in db[k].items() if s not in ('gold',t))
    items.append(dict(task=k,arm=a,i=i,correct=db[k]['gold'][a][i],target=db[k][t][a][i],control_fail=ctrl))
   base=evaluate(db[k],k,a,ids)
   suites.append(dict(task=k,arm=a,**base))
   pool={}
   if a in ['Dual','Adapter']:
    source=read('接口对弈'+('初测' if a=='Dual' else '复测')+'-12-20.json')[k]
    pool['Mock']={'p1':source['plus'],'n1':source['minus']}
    w={key:r['items'][k][a] for key,r in proxies['原位初验'][k].items()}
    assert all(v==proxies['原位诊断'][k][key]['items'][k][a][i].split(' ')[0] for key,r in w.items() for i,v in r.items())
    pool['Patch1']={key:w[key] for key in ['p1','n1']}
    pool['Patch']=w
   f='原位复验' if a in ['Dual','Adapter'] else '修订代理复验'
   fixed={key:r['items'][k][a] for key,r in proxies[f][k].items()}
   pool['Fixed1']={key:fixed[key] for key in ['p1','n1']}
   pool['Fixed']=fixed
   for name,v in pool.items():
    assert all(set(m)==set(ids) for m in v.values())
    keep=select(v,ids);chosen=select(v,ids,True)
    prediction=int(bool(keep));true=base['joint']
    qualified=sum(all(v[w][i] in ['pass','reject'] for w in v) for i in ids)
    errors=sum(x.startswith('error') for m in v.values() for x in m.values())
    flags=[n for n in v if n.startswith('n') and any(all(v[w][i]=='pass' for w in v if w.startswith('p')) and v[n][i]=='reject' for i in ids)]
    checks.append(dict(task=k,arm=a,method=name,complete_cases=qualified,errors=errors,total=len(ids)*len(v),separated=len(flags),accept=prediction,truth=true,fp=int(prediction>true),fn=int(prediction<true),trim=' '.join(chosen),trim_joint=evaluate(db[k],k,a,chosen)['joint']))
    if name in ['Patch','Fixed']:
     for w,r in v.items():
      for i,x in r.items():diag.append(dict(task=k,arm=a,method=name,world=w,i=i,status=x))
   if a=='Dual':
    good=[i for i in ids if evaluate(db[k],k,a,[i])['correct'] and not evaluate(db[k],k,a,[i])['affected']]
    selection.append(dict(task=k,failed=' '.join(i for i in ids if db[k]['gold'][a][i]!='pass'),strict_singletons=' '.join(i for i in ids if evaluate(db[k],k,a,[i])['joint']),diagnostic_ceiling=evaluate(db[k],k,a,good)['joint'],first=evaluate(db[k],k,a,ids[:1])['joint']))
 save('逐题真实评测',suites);save('逐例真实评测',items);save('逐题代理对照',checks);save('逐例代理执行',diag);save('单例上限诊断',selection)
 for a in data[k]:
  r=[v for v in suites if v['arm']==a];print(a,{c:sum(v[c] for v in r) for c in ['correct','hit','joint']},[v['task'] for v in r if v['joint']])
 for a,name in dict.fromkeys((v['arm'],v['method']) for v in checks):
  group=[v for v in checks if v['arm']==a and v['method']==name]
  raw.append(dict(arm=a,proxy=name,tasks=len(group),**{f:sum(v[f] for v in group) for f in ['complete_cases','errors','total','separated','accept','truth','fp','fn','trim_joint']},kept=sum(bool(v['trim']) for v in group)))
 save('代理汇总',raw);print(Path('代理汇总-12-20.csv').read_text())
 print('first / diagnostic upper',sum(v['first'] for v in selection),sum(v['diagnostic_ceiling'] for v in selection))
 for s in ['patch','patchfix','Review','Micro']:
  hist=[h for r in read('模型记录-12-20.json').values() for h in r[s]['history'] if len(h)==4]
  print(s,len(hist),sum(int(h[2].replace(',','') or '0') for h in hist))
 print('PASS')
if __name__=='__main__':run()
