"""Pure scoring over 4 by 4 acceptance relations. Never import generated modules."""
import csv,json,collections,itertools,math
from pathlib import Path
ARMS=['solo','context','solo_cross','cross']
MODES=['diag','same','matrix']
def write(f,rows):
 with open(f+'-12-20.csv','w') as fp:
  w=csv.DictWriter(fp,list(rows[0]),lineterminator='\n');w.writeheader();w.writerows(rows)
def read(n):return list(csv.DictReader(open(n+'-12-20.csv')))
def load(fname='SG执行-12-20.jsonl'):
 states=collections.defaultdict(dict)
 for part,v,pool in map(json.loads,open(fname)):
  for k,results in pool.items():
   assert k.rsplit('_',1)[0]==part and v not in states[k] and set(results)==set(ARMS)
   states[k][v]=results
 return states
def outcome(r,mode):
 if 'fatal' in r:return 'import'
 m=r['matrix']
 assert len(m)==4 and all(len(x)==4 for x in m)
 if any(x!='ok' for x in r['observed']):return 'call'
 ds=[m[i][i] for i in range(4)]
 if 'E' in ds:return 'predicate'
 if '0' in ds:return 'reject'
 if mode=='diag':return 'pass'
 same=[m[i][i^1] for i in range(4)]
 if 'E' in same:return 'predicate'
 if '0' in same:return 'unstable'
 if mode=='same':return 'pass'
 opp=[m[i][j] for i in range(4) for j in range(4) if (i//2)!=(j//2)]
 if 'E' in opp:return 'predicate'
 if '1' in opp:return 'insensitive'
 return 'pass'
def exact(w,l):return min(1,2*sum(math.comb(w+l,i) for i in range(min(w,l)+1))/2**(w+l))
def main():
 obs=load();meta={x['task']:int(x['previous_collision']) for x in read('样本')}
 assert set(meta)==set(obs) and len(meta)==28
 trace=[];detail=[];summary=[];compare=[];diagnoses=[]
 for k,r in sorted(obs.items()):
  group,neg=k.rsplit('_',1);tags=dict(task=k,group=group,collision=meta[k])
  assert set(r)=={'gold'}|{s.rsplit('_',1)[1] for s in obs if s.rsplit('_',1)[0]==group}
  ctrl=sorted(set(r)-{neg,'gold'})
  row=tags.copy()
  for a in ARMS:
   for v,d in r.items():
    x=d[a]
    trace.append(dict(tags,arm=a,version=v,role='gold' if v=='gold' else 'target' if v==neg else 'control',calls='|'.join(x.get('observed',[x.get('fatal','')])),cells='|'.join(x.get('matrix',[])),**{mode:outcome(x,mode) for mode in MODES}))
   for mode in MODES if a.endswith('cross') else ['diag']:
    policy=a if mode=='diag' else a+'_'+mode
    o={v:outcome(d[a],mode) for v,d in r.items()}
    good=o['gold']=='pass';diff=o[neg] not in ('pass','import')
    strict=o[neg] in ('reject','unstable','insensitive')
    spill=[v for v in ctrl if o[v]!='pass']
    result='correct_'+o['gold'] if not good else 'miss' if not diff else 'spill' if spill else 'hit' if strict else 'hit_error'
    row[policy]=result
    detail.append(dict(tags,policy=policy,good=int(good),target=int(good and diff),joint=int(good and diff and not spill),strict=int(good and strict and not spill),reason=result,gold=o['gold'],negative=o[neg],spill='|'.join(spill)))
  diagnoses.append(row)
 write('逐任务',diagnoses);write('每组判定',detail);write('交换矩阵',trace)
 for split in ['all','collision','additional']+sorted(set(t['group'] for t in detail)):
  sub=[r for r in detail if split=='all' or split==r['group'] or split in ('collision','additional') and r['collision']==int(split=='collision')]
  for a in dict.fromkeys(r['policy'] for r in sub):
   x=[r for r in sub if r['policy']==a]
   summary.append(dict(split=split,policy=a,n=len(x),**{m:sum(r[m] for r in x) for m in ['good','target','joint','strict']},spill=sum(r['reason']=='spill' for r in x)))
  for a,b in [('context','solo'),('solo_cross','solo'),('cross','context'),('cross','solo_cross'),('cross','solo'),('cross_same','cross'),('cross_matrix','cross'),('solo_cross_matrix','solo_cross'),('cross_matrix','context')]:
   for metric in ('good','joint','strict'):
    left={r['task']:r[metric] for r in sub if r['policy']==a};right={r['task']:r[metric] for r in sub if r['policy']==b}
    win=sorted(k for k in left if left[k]>right[k]);loss=sorted(k for k in left if left[k]<right[k])
    compare.append(dict(split=split,method=a,reference=b,metric=metric,n=len(left),w=len(win),l=len(loss),p=exact(len(win),len(loss)),wins='|'.join(win),losses='|'.join(loss)))
 write('组别统计',summary);write('配对统计',compare)
 for a in ARMS:
  d=[r for r in detail if r['policy']==a]
  print(a,collections.Counter(r['reason'] for r in d),[r['task'] for r in d if r['joint']])
if __name__=='__main__':main()
