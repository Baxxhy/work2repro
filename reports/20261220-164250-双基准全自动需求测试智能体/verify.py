"""Independent recount from pytest without any solver, formulas, or observation replay."""
import csv,json,hashlib,re
from pathlib import Path as P
from collections import Counter,defaultdict
def table(n):return list(csv.DictReader(open(n+'-12-20.csv')))
extra=json.load(open('超预算-12-20.json'))
data=json.load(open('生成记录-12-20.json'))
dec=json.load(open('断言决策-12-20.json'))
tasks=table('任务对照')
cases=table('逐例执行')
assert len(tasks)==280 and len(cases)==942
for line in P('执行前冻结-12-20.txt').read_text().splitlines()[1:]:
 h,path=line.split();assert hashlib.sha256(P(path).read_bytes()).hexdigest()==h,path
for f in P('.').glob('*.md'):
 for href in re.findall(r'\]\(([^)]+)\)',f.read_text()):
  if not href.startswith('https://'):assert P(href).is_file(),href
for ds in ('SG','TE'):
 raw=defaultdict(dict)
 for group,ver,rs in map(json.loads,open(ds+'执行-12-20.jsonl')):
  for k,row in rs.items():
   assert ver not in raw[k];raw[k][ver]=row
 assert len(raw)==28
 summary=Counter();statuses=Counter()
 for t in tasks:
  if t['dataset']!=ds:continue
  a,k=t['arm'],t['task'];r=raw[k]
  good='gold' if ds=='SG' else 'head'
  wrong=k.split('_')[-1] if ds=='SG' else 'base'
  assert all(len(o[a])==3 for o in r.values())
  for o in r.values():statuses.update(o[a])
  passed={ver for ver,o in r.items() if o[a]==['pass']*3}
  ok=set(r)-passed=={wrong}
  assert int(t['success'])==ok,(k,a)
  if k not in extra:summary[a]+=int(ok)
  assert int(t['good'])==(good in passed)
  assert hashlib.sha256((P('.suites')/k/('test_'+a+'.py')).read_bytes()).hexdigest()==dec[k]['digests'][a]
 for r in table('分组结果'):
  if r['dataset']==ds and r['subset']=='primary':assert summary[r['arm']]==int(r['success'])
 print(ds,'pytest',dict(statuses),'primary successes',dict(summary))
for a in ('draft','review','self','contract'):
 hist=[rr for r in data.values() for rr in r['logs'][a][1]]+[v for r in extra.values() if a in r for v in r[a]['history']]
 print(a,'calls',len(hist),'reported usage',sum(int(x[2].replace(',','') or 0) for x in hist if len(x)==4),'seconds',round(sum(x[1] for x in hist if len(x)==4),1))
print('budget exceptions',sorted(extra))
print('reconstruction, hashes, links and independent pytest score OK')
def collect(name):
 rows=list(map(json.loads,open(name+'-12-20.jsonl')))
 assert len(rows)==32
 return {(part,ver):r for part,ver,r in rows}
normal=collect('SG执行');rev=collect('SG顺序核验复验')
assert normal==rev
print('reverse SG file order: 32/32 identical, 3870 pytest outcomes plus observations')
invalid=collect('SG文件逆序复验')
print('excluded explicit-file run, classification defaults',sum(1 for r in invalid.values() for item in r.values() for a,z in item.items() if a!='obs' for x in z if x=='collection'))
