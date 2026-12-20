from evaluate import *
def replay():
 tasks=read('TE决策-12-20.json');truth=read('TE历史-12-20.json')
 r={}
 for f in ('TE实跑','TE依赖重跑'):
  p=P(f+'-12-20.jsonl')
  if not p.is_file():continue
  for k,s,v in map(json.loads,p.open()):r[k,s]=v[k]
 records=[];summary=[]
 for k,p in tasks.items():
  for cap,sets in p['selected'].items():
   for arm in ['First','Review','Formal']:
    ids=sets[arm];real=[];err=[]
    for side in ['base','head']:
     result=r.get((k,side),{}).get(arm+cap)
     if ids and (not result or result[0] not in [0,1] or len(result[1])!=len(ids) or set(result[1])-{'pass','fail'}):err.append(side)
     real.append(result[1] if result else [])
    got=[x[0]+y[0] for x,y in zip(*real)] if not err else []
    expected=[truth[k][j-1] for j in ids]
    match='missing' if err else 'abstain' if not ids else 'ok' if got==expected else 'different'
    ok=int('fp' in got and all(a[1]=='p' for a in got))
    records.append(dict(task=k,arm=arm,k=cap,status=match,expected=' '.join(expected),observed=' '.join(got),observed_joint=ok,observed_hit=int('fp' in got)))
 write('TE重跑对照',records)
 for cap in ['1','3']:
  agreed={t for t in tasks if not any(v['task']==t and v['k']==cap and v['status']=='missing' for v in records)}
  for a in ['First','Review','Formal']:
   rr=[v for v in records if v['arm']==a and v['k']==cap]
   summary.append(dict(k=cap,arm=a,matched=sum(v['status']=='ok' for v in rr),different=sum(v['status']=='different' for v in rr),missing=sum(v['status']=='missing' for v in rr),abstain=sum(v['status']=='abstain' for v in rr),common=len(agreed),joint=sum(v['observed_joint'] for v in rr if v['task'] in agreed),hits=sum(v['observed_hit'] for v in rr if v['task'] in agreed)))
 write('TE重跑汇总',summary)
 print(P('TE重跑汇总-12-20.csv').read_text())
 print('missing',sorted({v['task'] for v in records if v['status']=='missing'}))
 print('different',sorted({v['task'] for v in records if v['status']=='different'}))
def risks():
 d=list(csv.DictReader(open('分层明细-12-20.csv')))
 rows=[]
 for b in ['TE','SG']:
  for group,pred in [('all',lambda r:True),('invalid',lambda r:r['valid']=='0'),('checked',lambda r:r['checked']=='1'),('risk0',lambda r:r['risk']=='0'),('risk1-2',lambda r:r['risk'] in ('1','2')),('risk3+',lambda r:int(r['risk'])>=3),('no_anchor',lambda r:r['cover']=='0')]:
   s=[r for r in d if r['data']==b and pred(r)]
   rows.append(dict(data=b,group=group,n=len(s),correct=sum(int(v['correct']) for v in s),hit=sum(int(v['hit']) for v in s),failed=sum(1-int(v['correct']) for v in s)))
 write('风险核对',rows)
 print(P('风险核对-12-20.csv').read_text())
if __name__=='__main__':replay();risks()
