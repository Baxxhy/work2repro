"""Offline paired scorer. Only interprets Boolean expressions on frozen observations."""
from auto import *
from agent import parse_expr
from logic import value
from collections import Counter,defaultdict
import csv,itertools,math
def write(p,rows):
 with open(p+'-12-20.csv','w') as f:
  w=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator='\n');w.writeheader();w.writerows(rows)
meta={r['task']:r for r in csv.DictReader(open('抽样清单-12-20.csv'))}
data=json.load(open('生成记录-12-20.json'));dec=json.load(open('断言决策-12-20.json'))
extra=json.load(open('超预算-12-20.json'))
assert set(data)==set(meta)==set(dec)
states=defaultdict(dict)
for ds in ('SG','TE'):
 for part,ver,items in map(json.loads,open(ds+'执行-12-20.jsonl')):
  for k,r in items.items():
   assert ver not in states[k] and (k.rsplit('_',1)[0] if ds=='SG' else k)==part
   states[k][ver]=r
assert set(states)==set(data)
cases=[];tasks=[];counters=[];mismatch=[];diff=[]
for k,r in data.items():
 sg=k.startswith('test_');ds='SG' if sg else 'TE';t=states[k]
 repo=meta[k]['repo'];group=k.rsplit('_',1)[0] if sg else repo
 tags=dict(dataset=ds,task=k,group=group,old=int(meta[k]['previous_pilot']),extra=int(k in extra))
 gold='gold' if sg else 'head';target=k.split('_')[-1] if sg else 'base'
 assert set(t)==({gold}|{i.split('_')[-1] for i in data if i.rsplit('_',1)[0]==group}) if sg else set(t)=={'base','head'}
 others=set(t)-{gold,target}
 _,obs=validate(r['source']);mat={a:defaultdict(list) for a in ARMS}
 for j,(fn,(names,old)) in enumerate(obs.items()):
  info=dec[k]['checks'][fn];c=r['contracts'][fn];fms=dec[k]['expressions'][fn]
  seen=set();changed=Counter()
  for ver,s in t.items():
   x=s['obs'][j];row=dict(tags,case=j,version=ver,obs=''.join(map(str,x)) if isinstance(x,list) else x)
   if isinstance(x,list):
    assert len(x)==len(names)
    seen.add(tuple(x));v=dict(zip(names,map(bool,x)))
   for a in ARMS:
    pred=('pass' if value(parse_expr(fms[a],names,600),v) else 'assert') if isinstance(x,list) else x
    actual=s[a][j]
    if (actual=='pass')!=(pred=='pass') or actual=='other' or (actual=='collection' and not str(pred).startswith('collection/')):
     mismatch.append([k,j,ver,a,pred,actual])
    row[a]=pred;mat[a][ver].append(pred)
   for a in ARMS:
    if row[a]!=row['formal']:changed[a]+=1
   if len(set(row[a] for a in ARMS))>1:diff.append(row)
   cases.append(row)
  def hit(key):return bool(info[key] and tuple(int(info[key][n]) for n in names) in seen)
  counters.append(dict(tags,case=j,fn=fn,status=info['status'],domain=info['states'],observed=len(seen),fp=int(bool(info['fp'])),fnmiss=int(bool(info['fn'])),fp_hit=int(hit('fp')),fn_hit=int(hit('fn')),**{a+'_changed':int(info['changed'][a]) for a in ARMS},**{'vs_'+a:int(info['different'][a]) for a in ARMS},**{'real_vs_'+a:changed[a] for a in ARMS},**fms))
 for a,m in mat.items():
  good=all(z=='pass' for z in m[gold]);reject=any(z!='pass' for z in m[target])
  control=all(all(z=='pass' for z in m[u]) for u in others)
  joint=good and reject and control
  reason=('gold_error' if any(z not in ('pass','assert') for z in m[gold]) else 'gold_assert') if not good else 'miss' if not reject else 'spill' if not control else 'success'
  tasks.append(dict(tags,arm=a,good=int(good),good_reject=int(good and reject),control=int(control),success=int(joint),strict=int(joint and 'assert' in m[target]),reason=reason,gold='|'.join(m[gold]),target='|'.join(m[target]),spill='|'.join(sorted(u for u in others if any(z!='pass' for z in m[u])))))
write('任务对照',tasks);write('逐例执行',cases);write('逻辑核对',counters)
if diff:write('实际判定差异',diff)
print('pytest comparisons',len(cases)*len(ARMS),'mismatches',len(mismatch),mismatch[:6])
if mismatch:dump('差异核验-12-20.json',mismatch)
assert not mismatch
summary=[]
for ds in ['SG','TE']:
 for subset in ['primary','new','previous','extended']:
  ts=[t for t in tasks if t['dataset']==ds and (subset not in ('previous','new') or t['old']==int(subset=='previous'))]
  def counts(r,metric='success'):return r[metric] if subset=='extended' or not r['extra'] else 0
  form={r['task']:counts(r) for r in ts if r['arm']=='formal'}
  for a in ARMS:
   rows=[r for r in ts if r['arm']==a];n=len(rows)
   win=sum(counts(r)>form[r['task']] for r in rows)
   loss=sum(counts(r)<form[r['task']] for r in rows)
   p=min(1,2*sum(math.comb(win+loss,j) for j in range(min(win,loss)+1))/2**(win+loss))
   vals={metric:sum(counts(r,metric) for r in rows) for metric in ('good','good_reject','success','strict')}
   reasons=Counter('budget' if r['extra'] and subset!='extended' else r['reason'] for r in rows)
   summary.append(dict(dataset=ds,subset=subset,arm=a,n=n,**vals,rate=round(vals['success']/n,5),formal_wins=loss,formal_losses=win,paired_p=p,**{v:reasons[v] for v in ['budget','gold_error','gold_assert','miss','spill']}))
   if subset=='primary':print(ds,a,vals,'formal W/L',loss,win,dict(reasons))
 rows=[x for x in counters if x['dataset']==ds and not x['extra']]
 print(ds,len(rows),Counter(x['status'] for x in rows))
 for m in ('fp','fnmiss','fp_hit','fn_hit','vs_self','vs_rule','vs_direct','real_vs_review','real_vs_self','real_vs_rule','real_vs_direct'):
  print(m,sum(x[m] for x in rows),'tasks',len({x['task'] for x in rows if x[m]}))
write('分组结果',summary)
print('rows',len(cases),'different',len(diff))

