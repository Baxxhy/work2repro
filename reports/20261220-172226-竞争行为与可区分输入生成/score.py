"""Post-freeze scorer. No generation and no imports of target code."""
from pathlib import Path
import csv,json,itertools,math,collections
from solve import GRID,ALL,coverage
def write(name,rows):
 with open(name+'-12-20.csv','w') as f:
  w=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator='\n');w.writeheader();w.writerows(rows)
def read(name):return json.load(open(name+'-12-20.json'))
def load_states(ds):
 out=collections.defaultdict(dict)
 for group,v,pack in map(json.loads,open(ds+'执行-12-20.jsonl')):
  for k,x in pack.items():
   assert (k if ds=='TE' else k.rsplit('_',1)[0])==group
   assert v not in out[k] and len(x['grid'])==16 and len(x['free'])==3
   out[k][v]=x
 return out
def passall(vals):return all(v=='pass' for v in vals)
def hit(v):return v=='assert' or v.startswith('error/')
def evaluate(sel,pos,neg,others):
 good=passall(pos[n] for n in sel)
 control=all(passall(z[n] for n in sel) for z in others)
 active=any(hit(neg[n]) for n in sel)
 direct=any(neg[n]=='assert' for n in sel)
 success=good and active and control
 reason='ok' if success else ('correct_error' if any(pos[n] not in ('pass','assert') for n in sel) else 'correct_assert') if not good else 'miss' if not active else 'spill'
 return dict(good=int(good),target=int(good and active),success=int(success),strict=int(success and direct),reason=reason)
def exact(a,b):
 return min(1,2*sum(math.comb(a+b,i) for i in range(min(a,b)+1))/2**(a+b))
def joined(xs):return '|'.join(map(str,xs))
def run():
 meta={r['task']:r['repo'] for r in csv.DictReader(open('样本清单-12-20.csv'))}
 sel=read('反例与选例');rec=read('模型生成')
 assert set(meta)==set(rec)==set(sel) and len(sel)==31
 cases=[];scores=[];opps=[];summary=[];models=[];diag=[]
 for ds in ['SG','TE']:
  sg=ds=='SG';obs=load_states(ds)
  assert set(obs)=={k for k in sel if k.startswith('test_')==sg}
  for k,t in sorted(obs.items()):
   group=k.rsplit('_',1)[0] if sg else meta[k]
   tags=dict(ds=ds,task=k,group=group)
   ref='gold' if sg else 'head';bad=k.split('_')[-1] if sg else 'base'
   ctrls=sorted(set(t)-{ref,bad})
   assert len(ctrls)==({'test_deprecated_fields':10,'test_pipeline':7,'test_titles':5,'test_experimental_arguments_schema':2}[group] if sg else 0)
   assert not rec[k]['over']
   tr=sel[k];masks=tr['masks'];w=tr['witnesses'];arms=tr['arms']
   def vectors(a):
    return t[ref][a],t[bad][a],[t[v][a] for v in ctrls]
   vec=vectors('grid')
   allsets=[evaluate(u,*vec) for u in ALL]
   useful={n for n in range(16) if evaluate([n],*vec)['success']}
   strong={n for n in useful if vec[1][n]=='assert'}
   admissible={n for n in range(16) if vec[0][n]=='pass' and all(v[n]=='pass' for v in vec[2])}
   anyposs=any(x['success'] for x in allsets)
   assert anyposs==(bool(useful) and len(admissible)>=3)
   predicted=set().union(*map(set,masks))
   for j,model in enumerate(rec[k]['models']['models']):
    models.append(dict(tags,model=j,behavior=model['behavior'],observable=model['observable'],expected=model['expected'],alternative=model['alternative'],sensitive=model['sensitive'],witnesses=joined(w[j]),selected=joined(sorted(set(w[j])&set(arms['formal']))),observed_joint=joined(sorted(set(w[j])&useful))))
   opps.append(dict(tags,valid=len(tr['valid']),distinct=len(masks),unsat=w.count([]),predicted=len(predicted),good=len(admissible),useful=joined(sorted(useful)),direct=joined(sorted(strong)),overlap=len(useful&predicted),feasible=int(anyposs),feasible_strict=int(any(x['strict'] for x in allsets)),random=sum(x['success'] for x in allsets)/len(ALL),random_strict=sum(x['strict'] for x in allsets)/len(ALL)))
   detail={}
   for key in ['grid','free']:
    pos,neg,controls=vectors(key)
    for n,v in enumerate(pos):
     cs=evaluate([n],pos,neg,controls)
     cases.append(dict(tags,kind=key,n=n,ij=joined(GRID[n]) if key=='grid' else '',valid=int(n in tr['valid']) if key=='grid' else '',predicted=coverage([n],masks) if key=='grid' else '',positive=v,negative=neg[n],rejected_controls=joined(a for a in ctrls if t[a][key][n]!='pass'),chosen=joined(a for a,u in arms.items() if n in u) if key=='grid' else 'free',**cs))
   for a,u in dict(free=[0,1,2],**arms).items():
    p,b,other=vectors('free' if a=='free' else 'grid')
    e=evaluate(u,p,b,other)
    scores.append(dict(tags,arm=a,indices=joined(u),covered=tr['coverage'].get(a,''),positive=joined(p[n] for n in u),negative=joined(b[n] for n in u),**e))
    detail[a]=e['reason']
   diag.append(dict(tags,**detail,reachable=int(anyposs),strict_possible=int(any(x['strict'] for x in allsets)),witnesses=joined(sorted(useful)),formal_inputs=joined(arms['formal'])))
 for ds in ['SG','TE','total']:
  ts=[x for x in scores if ds=='total' or x['ds']==ds]
  for metric in ('success','strict'):
   f={x['task']:x[metric] for x in ts if x['arm']=='formal'}
   for a in ['free','self','rule','valid_rule','greedy','formal']:
    s=[x for x in ts if x['arm']==a];g=sum(x[metric] for x in s)
    win=sum(x[metric]<f[x['task']] for x in s);loss=sum(x[metric]>f[x['task']] for x in s)
    summary.append(dict(ds=ds,metric=metric,arm=a,n=len(s),good=sum(x['good'] for x in s),target=sum(x['target'] for x in s),ok=g,rate=round(g/len(s),5),formal_wins=win,formal_losses=loss,paired_p=exact(win,loss),covered=sum(x['covered'] for x in s) if a!='free' else ''))
  os=[x for x in opps if ds=='total' or x['ds']==ds]
  print(ds,'opportunities',[(m,round(sum(x[m] for x in os),4)) for m in ['feasible','feasible_strict','random','random_strict','distinct','unsat','predicted','overlap']])
  print(ds,'reasons',collections.Counter(x['reason'] for x in ts if x['arm']=='formal'))
  print(ds,'formal winners',[(x['task'],x['group'],x['strict']) for x in ts if x['arm']=='formal' and x['success']])
 for name,rs in [('逐输入执行',cases),('逐任务对照',scores),('判别机会',opps),('竞争行为',models),('主结果',summary),('逐任务诊断',diag)]:write(name,rs)
if __name__=='__main__':run()
