from judge import *
from sample import order
import time,subprocess
def make(g,v):
 pool=read('.sg');rows={}
 groups={}
 for k,z in v.items():
  if 3<=len(z.get('ids',[]))<=36:
   b=pool[k];target=tuple(str(u[1]) for u in b['entry'])
   groups.setdefault(target,[]).append(k)
 for a in groups.values():a.sort(key=order)
 keys=sorted([k for v in groups.values() for k in v],key=lambda k:(min(v.index(k) for v in groups.values() if k in v),order(k)))
 for k in keys[:5]:
  b=pool[k];z=v[k]
  rows[k]=dict(text=b['text'],code=b['code'],ids=z['ids'],signature=z['sig'],repo=k.split('.')[0])
 print(g,'eligible',len(keys),'selected',len(rows),flush=True)
 return rows
def main():
 done=set();allrows={};procs=[]
 for _ in range(250):
  for l in P('.sgdry').read_text().splitlines():
   try:g,d=json.loads(l)
   except Exception:continue
   if g in done:continue
   rows=make(g,d);allrows.update(rows);done.add(g)
   dump('.sgselected',allrows);dump('.sg_'+g,rows)
   with open('分批冻结-12-20.txt','a') as o:print(sha(P('.sg_'+g).read_text()),g,file=o)
   procs.append(subprocess.Popen([sys.executable,'-B','-u','judge.py','.sg_'+g,'4'],stdout=open('.sglog','a'),stderr=subprocess.STDOUT))
  if len(done)==4:break
  time.sleep(5)
 for p in procs:p.wait()
if __name__=='__main__':main()
