from pathlib import Path
import csv,collections
from collections import Counter,defaultdict
D=Path(__file__).parent
def read(n):
 with (D/(n+'-12-20.csv')).open() as f:return list(csv.DictReader(f))
def save(n,a):
 with (D/(n+'-12-20.csv')).open('w',newline='') as f:
  w=csv.DictWriter(f,fieldnames=a[0]);w.writeheader();w.writerows(a)
sg=read('SG任务');te=read('TE任务');cases=read('TE用例')
for r in te:
 for k in ['n','pp','ff','fp','pf','errors','cfg','changed','ec','entry']:r[k]=int(r[k])
 r['dirty']=int(bool(r['ff']+r['pf']+r['errors']))
 r['clean_flip']=int(not r['dirty'] and r['fp']>0)
assert len(te)==len(set(r['id'] for r in te))==517 and sum(r['n']>0 for r in te)==507
assert len(sg)==len(set(a['id'] for a in sg))==291
assert [sum(int(r[k]) for r in sg) for k in ['sound','fp','cross','det']]==[102,57,64,164]
assert len(cases)==6720 and Counter(r['direction'] for r in cases)==dict(pp=3987,ff=2269,fp=373,pf=91)
bytask=defaultdict(list)
for c in cases:bytask[c['id']].append(c)
for r in te:
 t=bytask[r['id']]
 assert r['n']==len(t) and all(sum(c['direction']==k for c in t)==r[k] for k in ['pp','ff','fp','pf'])
def bins(rows,key):
 b=defaultdict(list)
 for r in rows:b[tuple(r[z] for z in key.split())].append(r)
 return b
prs=[]
for (repo,pr),v in bins(te,'repo pr').items():
 hits=any(t['fp'] for t in v); dirty=any(t['dirty'] for t in v);full=all(t['n'] for t in v)
 prs.append(dict(repo=repo,pr=pr,tasks=len(v),paired=sum(t['n']>0 for t in v),dirty=int(dirty),flip=int(hits),taskstrict=int(any(t['clean_flip'] for t in v)),prstrict=int(full and hits and not dirty)))
save('TE逐PR',prs)
assert len(prs)==330 and [sum(r[k] for r in prs) for k in ['flip','taskstrict','prstrict']]==[109,22,10]
for n,rows in [('SG',sg),('TE',te)]:
 out=[]
 for (repo,),v in bins(rows,'repo').items():
  if n=='SG':
   a=dict(repo=repo,tasks=len(v),sound=sum(int(t['sound']) for t in v),miss=sum(t['det']=='0' for t in v),fp=sum(int(t['fp']) for t in v),cross_only=sum(t['group']=='仅跨规格失分' for t in v))
  else:
   a=dict(repo=repo,tasks=len(v),paired=sum(t['n']>0 for t in v),dirty=sum(t['dirty'] for t in v),flip=sum(t['fp']>0 for t in v),clean_flip=sum(t['clean_flip'] for t in v),cases=sum(t['n'] for t in v),head_failed=sum(t['ff']+t['pf'] for t in v))
  out.append(a)
 save(n+'项目',out)
 print(n,len(out),sorted(out,key=lambda t:-t['tasks'])[:5])
assert len(bins(te,'repo'))==163 and len(bins(sg,'repo'))==13
print('TE',Counter(r['group'] for r in te))
print('SG',Counter(r['group'] for r in sg))
print('sg cats',[(cat,len(v),sum(t['sound']=='1' for t in v)) for cat,v in bins(sg,'category').items()])
for group,v in bins(sg,'group').items():
 print(group,Counter('unknown' if not a['hit'] else 'full' if float(a['hit'])==1 else 'none' if float(a['hit'])==0 else 'partial' for a in v))
print('dirty repo',len(set(r['repo'] for r in te if r['dirty'])))
print('TE first',Counter(r['group'] for r in te if r['source']!='retry1'))
print('TE change per task',Counter(('full' if r['changed']==r['cfg'] else 'partial',bool(r['fp'])) for r in te if r['cfg']))
print('TE top failures by use',sorted([(sum(r['ff']+r['pf'] for r in v),sum(r['n'] for r in v),repo) for repo,v in bins(te,'repo').items()],reverse=True)[:6])
print('TE type breakdown',Counter(r['head'] for r in cases if r['head']))
print('TE environment',Counter(a['after'] for a in read('版本对照') if a['side']=='head'))
print('uncertainty',[(r['tasks'],r['pr'],r['dirty'],r['flip']) for r in prs if 'uncertainty' in r['repo']])
print('TE head all fail',sum(t['ff']+t['pf']==t['n']>0 for t in te))
print('TE no oracle in head failures',sum(t['dirty'] and not any(a['head'] in ['断言及显式失败','未抛预期异常'] for a in bytask[t['id']]) for t in te))
print('TE fn',sum(r['pp']+r['fp'] for r in te),sum(r['fp'] for r in te if r['dirty']))
print('OK')


rr=read('TE重复报错')
assert len(rr)==507 and sum(int(a['same_first']) for a in rr)==2126 and sum(int(a['repeat_cases']) for a in rr)==1344
assert len(read('SG入口复核'))==22 and sum(a['binding_name']=='0' and a['group']=='漏检' for a in sg)==55
assert sum(a['fp']=='1' and a['gold_first']==a['mutant_first'] and a['gold_kind']==a['target_kind'] for a in sg)==46
assert sum(a['group']=='漏检' and int(a['truncated']) for a in sg)==0
assert sum(a['in_spec']=='1' for a in sg)==66
assert sum(a['clean_flip'] for a in te)==34 and sum(a['dirty'] for a in te)==446
assert sum(a['fp']>0 for a in te)==166
print('trace comparisons and diagnostic subsamples checked')

