from verify import *
parity('SG触发-12-20.jsonl','SG触发复核-12-20.jsonl',['symbol','activation'])
s=load_any('SG触发-12-20.jsonl');first=load()
notes=json.load(open('触发检查-12-20.json'))
results=json.load(open('SG_active.json'))
pool=json.load(open('SG_review.json'))
assert set(s)==set(notes)==set(first)==set(results)
prev=read('补验判定')
policies=['seed','self','rule','note','checked','symbol','activation']
scores={(x['task'],x['policy']):x for x in prev}
tasks=[];tables=[];pairs=[];detail=[]
for k in sorted(s):
 g,n=k.rsplit('_',1)
 check=notes[k];row=dict(task=k,group=g,signal=check['diagnosis'] if check else 'unavailable')
 assert set(s[k])==set(first[k])
 for a in policies:
  if a in ['symbol','activation']:
   if not check:assert results[k][a]==pool[k]['self']
   q={v:outcome(r[a],'diag') for v,r in s[k].items()}
   ok=q['gold']=='pass';target=ok and q[n] not in ('pass','import')
   bad=[v for v in s[k] if v not in ('gold',n) and q[v]!='pass']
   joint=target and not bad;strict=joint and q[n]=='reject'
   label='correct_'+q['gold'] if not ok else 'miss' if not target else 'spill' if bad else 'hit' if strict else 'hit_error'
   scores[k,a]=dict(task=k,policy=a,good=int(ok),target=int(target),joint=int(joint),strict=int(strict),reason=label,gold=q['gold'],negative=q[n],spill='|'.join(bad))
   if not check:assert label==scores[k,'self']['reason']
   detail.append(scores[k,a])
  row[a]=scores[k,a]['reason']
 tasks.append(row)
write('触发逐例',tasks);write('触发判定',detail)
for split in ['all','selected','flag','candidate','unavailable']+sorted({r['group'] for r in tasks}):
 sub=[x['task'] for x in tasks if split in ('all',x['group'],x['signal']) or split=='selected' and notes[x['task']] or split=='flag' and x['signal'] in ['absent','masked_candidate']]
 for a in policies:
  tables.append(dict(split=split,policy=a,n=len(sub),**{m:sum(int(scores[k,a][m]) for k in sub) for m in ['good','target','joint','strict']}))
 for a,b in [('symbol','self'),('activation','self'),('activation','rule'),('activation','symbol')]:
  for m in ['joint','good']:
   diff=lambda p,q:[k for k in sub if int(scores[k,p][m])>int(scores[k,q][m])]
   w,l=diff(a,b),diff(b,a)
   pairs.append(dict(split=split,method=a,ref=b,metric=m,w=len(w),l=len(l),p=exact(len(w),len(l)),wins='|'.join(w),losses='|'.join(l)))
write('触发统计',tables);write('触发配对',pairs)
for x in tables[:7]:print(*x.values())
logs=json.load(open('触发推理-12-20.json'))
for a in policies[-2:]:
 h=[e for t in logs.values() if a in t for e in t[a][1] if len(e)==4]
 print(a,len(h),sum(int(i[2].replace(',','') or 0) for i in h))
