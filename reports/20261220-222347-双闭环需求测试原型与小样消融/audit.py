"""Offline checks for both frozen runs. No CLI credentials or benchmark checkouts needed."""
from pathlib import Path
import json,csv,hashlib,ast,collections,statistics
from score import write,run,arms
from formal import solve,positive,canon
def read(p):return json.loads(Path(p).read_text())
def proxy(g):return all(x=='pass' for x in g['plus'].values()) and 'reject' in g['minus'].values()
def metrics(f,arms):
 d={}
 for group,state,pool in map(json.loads,open(f)):
  for k,v in pool.items():
   assert state not in d.setdefault(k,{})
   d[k][state]=v
 out={}
 for k,states in d.items():
  t=k.rsplit('_',1)[1]
  for a in arms:
   g=states['gold'][a];b=states[t][a]
   assert g and all(set(s[a])==set(g) for s in states.values())
   ok=all(v=='pass' for v in g.values())
   hit=any(v=='pass' and b[i]=='reject' for i,v in g.items())
   cnt=sum(any(v!='pass' for v in s[a].values()) for n,s in states.items() if n not in ['gold',t])
   out[k,a]=dict(correct=int(ok),hit=int(hit),affected=cnt,joint=int(ok and hit and not cnt))
 return d,out
def audit():
 for f in ['冻结-12-20.txt','补验冻结-12-20.txt']:
  for line in Path(f).read_text().splitlines()[1:]:
   h,file=line.split('  ');assert hashlib.sha256(Path(file).read_bytes()).hexdigest()==h,file
 run()
 orig,m=metrics('SG执行-12-20.jsonl',['Dual'])
 rep,am=metrics('SG补验-12-20.jsonl',['Dual','Adapter'])
 assert len(orig)==len(rep)==8
 assert all(orig[k][s]['Dual']==rep[k][s]['Dual'] for k in orig for s in orig[k])
 print('SG repeat same states',sum(len(v) for v in orig.values()))
 r=[];stats=[]
 samples=read('SG_api.json')
 for k in sorted(orig):
  for a,phase in [('Dual','初测'),('Adapter','复测')]:
   z=read('接口对弈'+phase+'-12-20.json')[k]
   assert samples[k][a]['cases']==samples[k]['Dual']['cases']
   r.append(dict(task=k,arm=a,proxy=int(proxy(z)),**am[k,a]))
 write('接口补验逐题',r)
 for a in ('Dual','Adapter'):
  group=[v for v in r if v['arm']==a]
  print(a,{n:sum(v[n] for v in group) for n in ['proxy','correct','hit','affected','joint']},'gated joint',sum(v['proxy']*v['joint'] for v in group))
 d=read('假设与修订-12-20.json');assert len(d)==16
 gated=list(csv.DictReader(open('用例门控-12-20.csv')))
 assert len(gated)==192
 for k,v in d.items():
  for name,p in v.items():
   if name.endswith('plan'):
    assert solve(p['rows'])['witness']==p['formal']['witness']
    assert [c['i'] for c in p['rows'] if c['kind']=='dispute']==[q['i'] for q in p['formal']['witness']]
  p=v.get('fixplan',v['plan']);verdict={j['i']:j['allow'] for j in p['rulings']}
  verdict.update({j['i']:j['allow'] for j in v.get('Dualrev',{}).get('recheck',[])})
  for a in ['Inner','Dual']:
   o=read('修复后对弈-12-20.json')[k][a]
   bundle=read('修复后代理-12-20.json')[k][a]
   mod=ast.parse(bundle['code']);fn=next(f for f in mod.body if f.name=='observe')
   w=ast.literal_eval(fn.body[0].value.value)
   assert sorted(w)==sorted(o)
   for c in p['rows']:
    i=c['i'];ps=positive(c,verdict.get(i),a=='Dual')
    assert [canon(w[n]) for n in w if n.startswith(str(i)+'_p')]==list(map(canon,ps))
    if f'{i}_n' in w:
     assert canon(w[f'{i}_n']) not in {canon(c['a']),canon(c['b'])}
   suite=read(('SG' if k.startswith('test_') else 'TE')+'_probes.json')[k][a]
   cards=[g for g in gated if g['k']==k and g['a']==a and g['kept']=='True']
   assert len(cards)<=4 and sorted(suite['cases'])==sorted(g['i'] for g in cards)
   assert not cards or any(g['witness']=='True' for g in cards)
   assert all(g['ground']=='True' and g['sound']=='True' and all(o[n]=='pass' for n in o if n.startswith(g['i']+'_p')) for g in cards)
  stats.append(dict(task=k,raw=len(v['plan']['formal']['witness']),current=len(p['formal']['witness']),queried=len(p['rulings']),unresolved=sum(q['allow']=='unresolved' for q in p['rulings']),reverse=len(v.get('Dualrev',{}).get('recheck',[])),ms=p['formal']['ms']))
 write('逐题分歧',stats)
 print('solver', {f:sum(s[f] for s in stats) for f in ['raw','current','queried','unresolved','reverse','ms']})
 for phase in ['修复前','修复后']:
  dd=read(phase+'对弈-12-20.json')
  for a in ['Inner','Dual']:
   print(phase,a,collections.Counter(('n' if n.endswith('n') else 'p',s) for t in dd.values() for n,s in t[a].items()))
 for q in ['TE_probes.json','SG_probes.json','SG_api.json']:
  for k,data in read(q).items():
   for a,v in data.items():
    assert len(v['cases'])<=4;compile(v['code'],q,'exec')
 for f in Path('.').glob('*.py'):compile(f.read_text(),str(f),'exec')
 for tag,history in [('Main',[v['history'] for s in read('推理成本-12-20.json').values() for v in s.values()]+[read('拦截记录-12-20.json')['history']]),('API',[v['history'] for s in read('接口替身-12-20.json').values() for v in s.values()])]:
  attempts=[m for h in history for m in h if len(m)==4]
  print(tag,'recorded calls',len(attempts),'CLI tokens',sum(int(m[2].replace(',','') or 0) for m in attempts),'missing token records',sum(not m[2] for m in attempts))
 print('PASS')
if __name__=='__main__':audit()
