import csv,json,re,collections,random
from pathlib import Path
D=Path(__file__).resolve().parent
db=json.loads((D/'.public.json').read_text())
def write(name,data):
 (D/name).write_text(json.dumps(data,ensure_ascii=False,sort_keys=True,indent=2)+'\n')
def sg(k):return '__' in k
reasons=collections.defaultdict(set)
alias=collections.defaultdict(set)
for k in db:
 alias[k].add(k)
 if sg(k):
  alias[k.split('.')[2]+'_'+k.rsplit('_',1)[1]].add(k)
pat=re.compile(r'(?<![\w])(?:'+'|'.join(map(re.escape,sorted(alias,key=len,reverse=True)))+r')(?!\w)')
for p in sorted(D.parent.glob('202612[12]*-*')):
 if p>=D:continue
 for f in p.iterdir():
  if not f.is_file() or f.stat().st_size>12000000:continue
  if f.suffix not in {'.md','.csv','.py','.json','.txt'}:continue
  if f.name.startswith('.') or f.name in ('plan.json','queue.json'):continue
  if f.suffix=='.json' and not any(x in f.name for x in ['排除','样本','抽样','冻结选择','清单','任务','pilot','准入']):continue
  ids={k for a in pat.findall(f.read_text(errors='ignore')) for k in alias[a]}
  for side in (True,False):
   sub={k for k in ids if sg(k)==side}
   if len(sub)>100 or ('092516' in p.name and f.suffix=='.csv') or ('014145' in p.name and len(sub)>30):continue
   for k in sub:reasons[k].add(p.name[:15]+'/'+f.name)
for p in D.parent.glob('20261221-*'):
 if p>=D or '014145' in p.name:continue
 for f in (p/'.work').glob('*'):
  if f.name in db:reasons[f.name].add(p.name[:15]+'/.work')
rows=csv.DictReader(next(D.parent.glob('20261220-154728*/TE任务*.csv')).open())
invalid={r['id'] for r in rows if r['group']=='无配对'}
assert len(invalid)==10
write('excluded_dev_tasks.json',dict(directed={k:sorted(v) for k,v in reasons.items()},prior_batch=sorted(db),unpaired=sorted(invalid)))
write('repositories.json',sorted({v['repo'].replace('__','/').split('/')[-1].lower() for v in db.values()}))
rng=random.Random(20261221172919)
plan={}
for side in [True,False]:
 pool=sorted(k for k in db if sg(k)==side and k not in reasons and k not in invalid)
 rng.shuffle(pool)
 repos=collections.defaultdict(list)
 for k in pool:repos[db[k]['repo']].append(k)
 print(side,'directed',sum(sg(k)==side for k in reasons),'available',len(pool),len(repos),'missing',set(v['repo'] for k,v in db.items() if sg(k)==side)-repos.keys())
 first=[x[0] for x in repos.values()]
 plan['SG' if side else 'TE']=(first+[k for k in pool if k not in first])
write('historical_pool.json',plan)
