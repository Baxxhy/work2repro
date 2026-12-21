"""Read frozen files only. Never execute generated code or call an evaluation harness."""
from pathlib import Path
import ast,csv,json,hashlib,sys,collections,warnings
warnings.simplefilter('ignore',SyntaxWarning)
A=Path(__file__).resolve().parent
D=A.parent/'20261221-205933-BlindCourtV2结构扰动与295题配对'
sys.path.insert(0,str(D))
from blindcourt.ledger import decode,assemble
from verify_results import read,verify,generate
from collections import Counter
def save(name,data):(A/name).write_text(json.dumps(data,ensure_ascii=False,indent=1,sort_keys=True)+'\n')
def table(name,rows):
 with (A/name).open('w',newline='',encoding='utf-8-sig') as f:
  w=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator='\n')
  w.writeheader();w.writerows(rows)
db=read(D/'.public.json')
pairs=[];traces=[];labels=[];projects=[];actions=[];extra=[]
def tests(code):
 return {x.name:ast.dump(x) for x in ast.parse(code).body if isinstance(x,ast.FunctionDef) and x.name.startswith('test_')}
for path in sorted((D/'.runs').glob('*/paired.json')):
 k=path.parent.name
 if k=='1322-000':continue  # unpaired at pause
 masked='__' in k
 head=dict(dataset='SG' if masked else 'TE',repo=db[k]['repo'],id=k)
 scores=read(path)
 pairs.append(dict(**head,scores=scores))
 for arm,a in scores.items():
  folder=path.parent/arm
  v=read(folder/'frozen.json')
  assert hashlib.sha256(v['code'].encode()).hexdigest()==a['sha']
  for stage in ['draft','code']:
   if v[stage]:assert read(path.parent/('grade-'+hashlib.sha256(v[stage].encode()).hexdigest()+'.json'))==a[stage]
  d=a['draft'];y=a['code']
  extra.append(dict(**head,arm=arm,initial=int(d['strict']),final=int(y['strict']),eligible=int(y['eligible']),hit=int(y['hit']),clean=int(y['clean']),same=int(v['code']==v['draft']),calls=a['calls'],rounds=len(v['history']),accepted=a['accepted'],fallback=int(v['fallback']),lost=int(d['strict'] and not y['strict']),gain=int(y['strict'] and not d['strict'])))
  if arm!='full':continue
  p=v['spec'].get('P',{});q=v['spec'].get('Q',{})
  h=v['history'];t=v['table'];rows=t['rows']
  files=sorted(folder.glob('request*.json'))
  assert len(files)==v['calls']
  responses=[read(f).get('answer',{}) for f in files]
  draws=[]
  for i,obj in enumerate(responses):
   if 'python' not in obj:continue
   try:
    pre,cs,obs=decode(obj['python'],masked)
    src=assemble(pre,cs,masked)
    draws.append((i+1,src,cs,obs))
   except Exception:pass
  assert len(h)==len(draws) and draws[0][1]==v['draft'],k
  pi,src,cs,obs=draws[0];initial=h[0]
  par=dict(code=src,monitor=True,pure=False,observer=obs)
  digest=hashlib.sha256(json.dumps(dict(real=par,mutate=par),sort_keys=True).encode()).hexdigest()
  ev=read(folder/(digest+'.events'))
  written=tests(v['code']);created=tests(v['draft'])
  for name,old,new in v['edits']:actions.append(dict(**head,old=old or 'new_id',new=new,delivered=int(name in written)))
  for ix,(name,c) in enumerate(cs.items()):
   item=initial[name];r=item['real'];key=str(ix) if masked else name
   mutants=[j['items'][key] for j in ev.get('mutate',[]) if j.get('items',{}).get(key,{}).get('injected') and j['items'][key]['status']!='skip']
   assert len(mutants)==item['mutations']
   errors=Counter(j['status'] for j in mutants)
   labels.append(dict(**head,index=ix,initial_label=item['label'],base_status=r['status'],entered=r.get('entered',0),internal=r.get('internal',''),observed=int(bool(r.get('observed'))),complete_x=int(bool(p) and set(c['x'])==set(p)),mutants=len(mutants),passes=errors['pass'],assertions=errors['reject'],other_failed=errors['fail']+errors['error'],init_errors=sum('__init__() should return None' in str(m.get('error')) for m in mutants),error_types='|'.join(sorted({m['error'][0] for m in mutants if m.get('error')})),initial_f2p=int(name in d.get('f2p',[])),final_f2p=int(name in y.get('f2p',[])),same_body=int(created.get(name)==written.get(name)),delivered=int(name in written)))
  states=[state for row in rows for state in row['states']]
  tagged=sum(any(c['x']==state for c in cs.values()) for state in states)
  matched=sum(any(c['x']==state and initial[c['id']]['real'].get('entered') for c in cs.values()) for state in states)
  protected={n:o for n,o in v['states'].items() if o['label']=='Protected-F2P' and n in written}
  exception={n for n,o in protected.items() if o['real'].get('internal') and o['real']['internal'] not in db[k]['text']}
  protected_true=set(protected)&set(y.get('f2p',[]))
  locks={n for n,o in initial.items() if o['label'] in ['Protected-F2P','Verified']}
  touched_lock={n for n in locks if any(n in later and later[n]['source']!=cs[n]['source'] for _,_,later,_ in draws[1:])}
  def pair_hit(row):
   return row['factor'] and all(any(c['x']==state and initial[n]['real'].get('entered') for n,c in cs.items()) for state in row['states'])
  entry=dict(**head,matched_pairs=sum(bool(pair_hit(r)) for r in rows),matrix=int(t['complete']),rows=len(rows),pairs=sum(bool(r['factor']) for r in rows),states=len(states),tagged=tagged,entered_tags=matched,assertless=sum(not j for r0 in rows for j in r0['assertions']),fixed=int(t.get('corrected',False)),draft_request=pi,after_draft=len(files)-pi,comparisons=len(h)-1,first_cases=len(initial),added=sum(x[1] is None for x in v['edits']),edited=sum(x[1] is not None for x in v['edits']),same=int(v['draft']==v['code']),fallback=int(v['fallback']),fallback_changed=int(v['fallback'] and v['draft']!=v['code']),only_fallback_last=int(v['fallback'] and v['code']==draws[-1][1] and v['draft']!=v['code']),locked=len(locks),touched_lock=len(touched_lock),locked_same=sum(written.get(n)==created[n] for n in touched_lock),protected=len(protected),protected_flip=len(protected_true),by_exception=len(exception),exception_flip=len(protected_true&exception),initial=int(d['strict']),final=int(y['strict']),hit=int(y['hit']),clean=int(y['clean']),eligible=int(y['eligible']),draft_hit=int(d['hit']),codex=int(scores['codex']['code']['strict']),codex_initial=int(scores['codex']['draft']['strict']),calls=a['calls'],observer=int(bool(obs)),raw_rules=len(responses[0].get('rules',[]) or []),rules=len(v['spec'].get('rules',[])),dropped=sum(bool(c.get('quote')) and ' '.join(c['quote'].split()) not in ' '.join(db[k]['text'].split()) for c in responses[0].get('rules',[]) if isinstance(c,dict)),real_edits=sum(n in created and n in written and created[n]!=written[n] for n in created),quarantine=sum('case' in c for c in v['explore']),vacuous=int(any(o['label']=='Vacuous' for o in initial.values())),verified=int(any(o['label']=='Verified' for o in initial.values())),pure_verified=int(all(o['label']=='Verified' for o in initial.values())))
  traces.append(entry)
verify(pairs)
assert len(pairs)==294, 'Use the paused snapshot only'
save('配对评分-12-21.json',pairs)
save('统计结果-12-21.json',generate(pairs))
for r in sorted({x['repo'] for x in traces}):
 g=[x for x in traces if x['repo']==r]
 projects.append(dict(dataset=g[0]['dataset'],repo=r,n=len(g),**{i:sum(x[i] for x in g) for i in ['initial','final','codex_initial','codex','protected','protected_flip','fallback']},wins=sum(x['final']>x['codex'] for x in g),loss=sum(x['final']<x['codex'] for x in g)))
for name,records in [('逐题轨迹',traces),('初稿逐例',labels),('合入动作',actions),('仓库分布',projects),('全部组别',extra)]:table(name+'-12-21.csv',records)
