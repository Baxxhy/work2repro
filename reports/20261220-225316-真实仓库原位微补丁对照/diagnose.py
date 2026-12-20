from score import *
from itertools import combinations
def main():
 data=read('SG_api.json');db=states('真实评测')
 result=[];subsets=[]
 for b,k,r in lines('单入口诊断'):
  for a,p in data[k].items():
   ids=p['cases'];w={n:x['items'][k][a] for n,x in r.items()}
   assert len(w)==4 and all(set(m)==set(ids) for m in w.values())
   good=select(w,ids);trim=select(w,ids,True)
   complete=sum(all(not m[i].startswith('error') for m in w.values()) for i in ids)
   result.append(dict(stage=b,task=k,arm=a,complete=complete,errors=sum(s.startswith('error') for m in w.values() for s in m.values()),passed=int(bool(good)),truth=evaluate(db[k],k,a,ids)['joint'],trim=' '.join(trim),trim_joint=evaluate(db[k],k,a,trim)['joint']))
 assert len(result)==32
 save('单入口对照',result)
 for b in ['原位','修复']:
  for a in ['Dual','Adapter']:
   chosen=[v for v in result if v['stage']==b and v['arm']==a]
   print(b,a,{n:sum(v[n] for v in chosen) for n in ['complete','errors','passed','trim_joint']},'accepted',[v['task'] for v in chosen if v['passed']])
 for size in range(1,5):
  for pos in combinations(range(4),size):
   successes=[];hit=[]
   for k,p in data.items():
    m=evaluate(db[k],k,'Dual',[p['Dual']['cases'][i] for i in pos])
    if m['joint']:successes.append(k)
    if m['hit']:hit.append(k)
   subsets.append(dict(size=size,positions=' '.join(str(i+1) for i in pos),joint=len(successes),hit=len(hit),successes=' '.join(successes)))
  v=[s['joint'] for s in subsets if s['size']==size]
  print('size',size,'positions',v,'avg',sum(v)/len(v))
 save('固定位置对照',subsets)
 for f in Path('.').glob('*.py'):compile(f.read_text(),f.name,'exec')
 print('PASS')
if __name__=='__main__':main()
