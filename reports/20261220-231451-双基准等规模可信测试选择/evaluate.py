import csv,json,collections,math,itertools,random,statistics,sys,hashlib
from pathlib import Path as P
def read(f):return json.loads(P(f).read_text())
def write(f,r):
 if r:
  with open(f+'-12-20.csv','w') as h:
   w=csv.DictWriter(h,list(r[0]),lineterminator='\n');w.writeheader();w.writerows(r)
def load_te():
 d=read('TE决策-12-20.json');labels=read('TE历史-12-20.json')
 result={}
 for k,r in d.items():
  y=labels[k];assert len(y)==len(r['ids'])
  result[k]=(r,[(s[1]=='p',s=='fp',True) for s in y])
 return result
def load_sg():
 result={};delta=[]
 for p in sorted(P('.').glob('SG_*执行-12-20.jsonl')):
  prefix=p.name.split('执行')[0];scores=read(prefix+'决策-12-20.json')
  if prefix=='SG_pypa':p=P('Hatch同目录复跑-12-20.jsonl')
  for g,states in map(json.loads,p.open()):
   for k,arms in states['gold'].items():
    rec=scores[k];target=k.rsplit('_',1)[1]
    assert len(states)>2 and target in states
    def lv(arm,x):
     ok=states['gold'][k][arm][x]=='pass'
     h=states[target][k][arm][x]=='reject'
     clear=all(o[k][arm][x]=='pass' for s,o in states.items() if s not in ('gold',target))
     return ok,h and ok,clear
    y=[lv('All',str(i+1)) for i in range(len(rec['ids']))]
    for arm,v in arms.items():
     if arm=='All':continue
     for x in v:
      if lv(arm,x)!=y[int(x)-1]:delta.append(dict(task=k,arm=arm,item=x))
    result[k]=(rec,y)
  assert set(scores)<=set(result)
 print('SG selection outcome changes',len(delta))
 write('SG重跑差异',delta)
 return result
def score(y,ids):
 b=[y[i-1] for i in ids]
 ok=bool(b) and all(v[0] for v in b)
 hit=any(v[1] for v in b)
 return int(ok),int(hit),int(ok and hit and all(v[2] for v in b))
def exact(y,k):
 n=len(y);den=math.comb(n,k)
 z=lambda count: math.comb(count,k)/den
 valid=[v for v in y if v[0] and v[2]]
 return z(sum(v[0] for v in y)),1-z(sum(not v[1] for v in y)),z(len(valid))-z(sum(not v[1] for v in valid))
def testp(w,l):
 n=w+l;return min(1,2*sum(math.comb(n,i) for i in range(min(w,l)+1))/2**n)
def poisson(ps,target):
 a=[1.]
 for p in ps:a=[(1-p)*x+p*y for x,y in zip(a+[0],[0]+a)]
 return min(1.,2*min(sum(a[:target+1]),sum(a[target:])))
def main(sg=True):
 allsets={'TE':load_te()}
 if sg:allsets['SG']=load_sg()
 raw=[];summary=[];pair=[];mc=[];risk=[];percase=[];byrepo=[];tiers=[]
 for b,data in allsets.items():
  print(b,len(data),sum(len(v[1]) for v in data.values()))
  for k,(r,y) in data.items():
   for i,c in enumerate(r['cards']):
    tiers.append(dict(data=b,task=k,case=i+1,valid=int(c['valid']),checked=int(any(st!='?' for _,st in c['protocol'])),risk=c['risk'],cover=len(c['cover']),tier1=list(c['grades'].values()).count(1),tier2=list(c['grades'].values()).count(2),tier3=list(c['grades'].values()).count(3),correct=int(y[i][0]),hit=int(y[i][1]),clean_controls=int(y[i][2])))
   for cap in [1,3]:
    groups={'All':list(range(1,len(y)+1)),**r['selected'][str(cap)],'Random':[]}
    rnd=[]
    for arm,ids in groups.items():
     if arm=='Random':
      ok,h,j=exact(y,cap)
      choices=[score(y,idx) for idx in itertools.combinations(range(1,len(y)+1),cap)]
      assert abs(j-statistics.mean(v[2] for v in choices))<1e-9
      rng=random.Random(b+k+str(cap))
      estimate=sum(rng.choice(choices)[2] for _ in range(10000))/10000
      mc.append(dict(data=b,task=k,k=cap,exact=j,mc10000=estimate))
     else:
      assert len(ids) in (0,len(y) if arm=='All' else cap)
      ok,h,j=score(y,ids)
     raw.append(dict(data=b,task=k,repo=r['repo'],n=len(y),k=cap,arm=arm,ids=' '.join(map(str,ids)),delivered=int(arm=='Random' or bool(ids)),correct=ok,hit=h,joint=j))
  for cap in [1,3]:
   z=[r for r in raw if r['data']==b and r['k']==cap]
   main={r['task']:r for r in z if r['arm']=='Formal'}
   for arm in ['All','First','Random','Review','Formal','NoRisk','NoCover','NoProtocol']:
    group=[r for r in z if r['arm']==arm]
    vals={n:sum(v[n] for v in group) for n in ['delivered','correct','hit','joint']}
    summary.append(dict(data=b,k=cap,arm=arm,tasks=len(group),**{n:round(m,4) for n,m in vals.items()}))
    if b=='SG':
     for repo in sorted(set(v['repo'] for v in group)):
      items=[v for v in group if v['repo']==repo]
      byrepo.append(dict(repo=repo,k=cap,arm=arm,tasks=len(items),hit=sum(v['hit'] for v in items),joint=sum(v['joint'] for v in items)))
    if arm in ['First','Review','Random']:
     if arm=='Random':
      pv=poisson([v['joint'] for v in group],sum(v['joint'] for v in main.values()));w=l=''
     else:
      w=sum(main[v['task']]['joint']>v['joint'] for v in group);l=sum(main[v['task']]['joint']<v['joint'] for v in group);pv=testp(w,l)
     pair.append(dict(data=b,k=cap,against=arm,win=w,loss=l,p=round(pv,8),holm=''))
   for k,r in main.items():
    m={v['arm']:v for v in z if v['task']==k}
    percase.append(dict(data=b,task=k,repo=r['repo'],k=cap,**{a:v['joint'] for a,v in m.items()},**{a+'_hit':m[a]['hit'] for a in ['All','Formal','First','Review']},selected=r['ids']))
 ordered=sorted([x for x in pair if x['k']==3 and x['against']!='Random'],key=lambda r:r['p'])
 p=0
 for i,v in enumerate(ordered):p=max(p,min(1.,(len(ordered)-i)*v['p']));v['holm']=round(p,8)
 for f,v in [('等量对照',summary),('任务配对',percase),('逐任务选择',raw),('随机校验',mc),('配对检验',pair),('分层明细',tiers),('SG分项目',byrepo)]:write(f,v)
 print(P('等量对照-12-20.csv').read_text())
 print(P('配对检验-12-20.csv').read_text())
 print('random avg absolute MC error',statistics.mean(abs(v['exact']-v['mc10000']) for v in mc))
if __name__=='__main__':main('te' not in sys.argv)
