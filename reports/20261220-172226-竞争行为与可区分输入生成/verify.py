"""Independent recount and file, evidence, solver and isolation checks."""
from pathlib import Path
import csv,json,hashlib,re,collections,ast
def rows(n):return list(csv.DictReader(open(n+'-12-20.csv')))
def load(n):return json.load(open(n+'-12-20.json'))
for ln in Path('执行前冻结-12-20.txt').read_text().splitlines()[1:]:
 h,f=ln.split()
 assert hashlib.sha256(Path(f).read_bytes()).hexdigest()==h,(f,h)
for md in Path('.').glob('*.md'):
 for href in re.findall(r'\]\(([^)]+)\)',md.read_text()):
  if not href.startswith('https://'):assert Path(href).exists(),href
M=load('模型生成');S=load('反例与选例')
assert len(S)==len(M)==31 and set(M)==set(S)
for phase in ['family','choice','models','free']:
 logs=[r for a in M.values() for r in a['history'][phase][1]]
 print(phase,'calls',len(logs),'usage',sum(int(r[2].replace(',','') or '0') for r in logs if len(r)==4))
for k,r in S.items():
 for a,h in r['digests'].items():
  f=Path('.suites')/k/('test_'+a+'.py')
  assert hashlib.sha256(f.read_bytes()).hexdigest()==h
  t=ast.parse(f.read_text())
  assert not any(isinstance(x,ast.Assert) and isinstance(x.test,ast.Tuple) for x in ast.walk(t))
  if a!='free':
   ns=[4*x.body[0].value.args[0].value+x.body[0].value.args[1].value for x in t.body if isinstance(x,ast.FunctionDef) and x.name.startswith('test_point_')]
   assert ns==(list(range(16)) if a=='grid' else r['arms'][a])
 for n in r['arms']['formal']:
  assert n in r['valid'] or r['fallback']
 assert r['coverage']['formal']>=r['coverage']['greedy']
print('witnesses',sum(len(x['witnesses']) for x in S.values()),'unsat',sum(x['witnesses'].count([]) for x in S.values()),'distinct',sum(len(x['masks']) for x in S.values()))
print('exhaustive optima checked by freeze replay. fallback count',sum(x['fallback'] for x in S.values()))
for ds in ('SG','TE'):
 obj=collections.defaultdict(dict)
 for group,v,pack in map(json.loads,open(ds+'执行-12-20.jsonl')):
  for k,x in pack.items():obj[k][v]=x
 assert sum(len(r) for r in obj.values())==(122 if ds=='SG' else 36)
 status=collections.Counter(v for r in obj.values() for versions in r.values() for t in versions.values() for v in t)
 print(ds,'individual outcomes',dict(sorted(status.items())))
 score=collections.Counter()
 armrows=[r for r in rows('逐任务对照') if r['ds']==ds]
 assert len(armrows)==6*len(obj)
 for t in armrows:
  k,a=t['task'],t['arm'];target=k.rsplit('_',1)[1] if ds=='SG' else 'base'
  src='free' if a=='free' else 'grid';idx=range(3) if a=='free' else S[k]['arms'][a]
  q={v:{z[src][n] for n in idx} for v,z in obj[k].items()}
  pos=all(acts=={'pass'} for v,acts in q.items() if v!=target)
  ok=pos and bool(q[target]-{'pass','unscored','collection'})
  strict=pos and 'assert' in q[target]
  assert ok==bool(int(t['success'])) and strict==bool(int(t['strict']))
  score[a]+=int(ok)
 print(ds,'joint',dict(score))
 assert all(int(r['ok'])==score[r['arm']] for r in rows('主结果') if r['ds']==ds and r['metric']=='success')
print('independent score, links, hashes and selected coordinates agree')
