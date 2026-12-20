from duel import *
from datetime import datetime
from zoneinfo import ZoneInfo
import csv
def freeze():
 pool={};cards=[];archive={};cost={}
 for k in read('.inputs'):
  pool[k]={};path=Path('.work')/k
  cost[k]={p.stem:{n:x[n] for n in ('model','key','history')} for p in path.glob('*.json') if 'history' in (x:=read(p))}
  archive[k]={p.stem:read(p) for p in path.glob('*.json') if p.stem.endswith(('plan','rev'))}
  for a in ['Direct','Outer','Ground','Inner','Dual']:
   inner=a in ['Inner','Dual'];fixed=inner or a=='Ground';p=plan(k,fixed)
   src=p['src'];pred=p['outer'] if a=='Outer' else base(src)
   inds=list(range(4))
   if inner:
    world,pred=material(k,a,True)
    o=read('修复后对弈-12-20.json')[k][a]
    good=[];strong=[]
    for i in range(6):
     pos=[s for n,s in o.items() if n.startswith(str(i)+'_p')]
     sound=bool(pos) and all(s=='pass' for s in pos)
     witness=sound and o.get(str(i)+'_n')=='reject'
     if sound:good.append(i)
     if witness:strong.append(i)
     cards.append(dict(k=k,a=a,i=i,ground=ground(k),sound=sound,witness=witness,positives=len(pos),negative=(str(i)+'_n' in o)))
    inds=(strong+[i for i in good if i not in strong])[:4] if ground(k) and strong else []
   code=without(src,'accept')+'\n\n'+pred+'\n'
   pool[k][a]=packet(code,{str(i):i for i in inds})
   if inner:
    for card in cards[-6:]:card['kept']=card['i'] in inds
    assert not conflicts(read('修复前对弈-12-20.json')[k][a]) or (path/(a+'rev.json')).exists()
 for d in ('TE','SG'):dump(d+'_probes.json',{k:v for k,v in pool.items() if (d=='SG')==k.startswith('test_')})
 dump('推理成本-12-20.json',cost);dump('假设与修订-12-20.json',archive)
 with open('用例门控-12-20.csv','w') as h:
  w=csv.DictWriter(h,fieldnames=list(cards[0]),lineterminator='\n');w.writeheader();w.writerows(cards)
 files=['TE_probes.json','SG_probes.json','inside.py','te_eval.py','sg_eval.py','假设与修订-12-20.json','用例门控-12-20.csv','修复后对弈-12-20.json','试验设计-12-20.md','评分口径-12-20.md','score.py']
 with open('冻结-12-20.txt','w') as h:
  print('#',datetime.now(ZoneInfo('Asia/Shanghai')).isoformat(),file=h)
  for f in files:print(hashlib.sha256(Path(f).read_bytes()).hexdigest(),f,sep='  ',file=h)
if __name__=='__main__':freeze()
