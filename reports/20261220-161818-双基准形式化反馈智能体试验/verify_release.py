"""Local verification of recorded outcomes, references and emitted tests."""
from pathlib import Path as P
import json,hashlib,csv,ast,re
from agent import produce,all_tasks
D=P(__file__).resolve().parent
def read(key):
 with (D/(key+'-12-20.csv')).open() as f:return list(csv.DictReader(f))
assert len(read('真实行为'))==128
assert len(read('判据代码对照'))==28
assert len(read('随机三例'))==16
assert len(read('判据干预'))==80
assert len(read('判定变化'))==12
assert {r['version'] for r in read('判定变化')}=={'S18'}
assert len(read('逐任务各组'))==96
assert len((D/'SG逐例-12-20.jsonl').read_text().splitlines())==21
assert (D/'TE复验-12-20.json').read_bytes()==(D/'TE逐例-12-20.json').read_bytes()
E=json.loads((D/'初次环境-12-20.json').read_text());T=json.loads((D/'TE逐例-12-20.json').read_text())
assert {k for k in E if E[k]!=T[k]}=={'0095','0472'}
assert all(not any('ModuleNotFoundError' in x for x in seq) for d in T.values() for seq in d.values())
for ds in ['SG','TE']:
 g=read('判据干预')
 for phase in ('old','new'):
  v=[sum(int(r[phase+'_joint']) for r in g if r['dataset']==ds and r['arm']==arm) for arm in ['draft','review','greedy','formal','enumerate']]
  print(phase,ds,v)
  assert v==([3,4,4,4,4] if ds=='TE' else ([3,4,3,3,3] if phase=='old' else [5,6,6,6,6]))
 count=0
 for r in read('真实行为'):
  if r['ds']!=ds:continue
  if 'formal' in r['arms'] and r['ref']=='pass' and r['target']!='pass':count+=1
 print(ds,'selected target flips',count)
n=0
for k in all_tasks:
 for arm in ('draft','review','greedy','formal','enumerate'):
  for mode in (False,True):
   trace,src=produce(k,arm,mode)
   assert len(set(trace['selected']))==3
   assert sum(isinstance(f,ast.FunctionDef) and f.name=='test_obligation' for f in ast.parse(src).body)==1
   n+=1
print('syntax-checked pytest outputs',n)
for f in D.iterdir():
 if f.suffix not in {'.md','.py','.json','.jsonl','.csv','.txt'}:continue
 s=f.read_text()
 if f.suffix=='.py':ast.parse(s)
 if f.suffix=='.md':
  for link in re.findall(r'\]\(([^)]+)\)',s):
   if not link.startswith('https://'):assert (D/link).is_file(),link
 assert not re.search(r'(?i)-----BEGIN [A-Z ]*PRIVATE KEY|gh[pousr]_[a-z0-9]{30,}|sk-[a-z0-9_-]{28,}|bearer\s+[a-z0-9_.-]{24,}',s),f
print('local links, parsed sources, credential patterns checked')
