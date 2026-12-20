"""Validate artifacts, independently of the reviewed package."""
import csv,json,hashlib
from pathlib import Path as P
def load(n):return json.loads(P(n+'-12-21.json').read_text())
assert hashlib.sha256(P('audit.py').read_bytes()).hexdigest()=='e4119e115a07cf94b3442f7f36c16708b8d5ad04936e9c8bdd8cd43d9ebaa732'
assert 'Ran 6 tests' in P('修订自测-12-21.txt').read_text()
for z,n,c in [(False,'默认环境','新增默认'),(True,'启用求解','新增求解')]:
 a=load(n);b=load(c)
 assert z==b['z3']==a['has_z3'] and a['helper_calls']==1
 assert len(a['tests'])==18 and all(t['meets'] for t in a['tests'])
 assert len(b['tests'])==20 and all(t['meets']==(t['group']=='control') for t in b['tests'])
 assert sum(t['meets'] for t in b['tests'])==4
 assert b['original_guard_probe']==dict(refine_calls=0,protected=[],rollbacks=[])
 if z:assert b['independent_query'][0] and b['tests'][6]['detail']['accepted']==['9']
 print(n,18,'previous checks passed;',4,'controls passed;',16,'deviations')
assert [t['actual'] for t in load('新增默认')['tests']]==[t['actual'] for t in load('新增求解')['tests']]
r=list(csv.DictReader(open('逐题接口-12-21.csv')))
assert len(r)==30 and len(set(i['repo'] for i in r))==20
assert sum(i['factory']=='1' and i['guard_recognizes']=='0' for i in r)==15
te=list(csv.DictReader(open('参数核对-12-21.csv')))
assert len(te)==248 and sum(t['previous']=='fp' for t in te)==35
for group,items,fp in [('unsupported',140,15),('zero',90,11),('named',18,9)]:
 t=[i for i in te if i['group']==group]
 assert len(t)==items and sum(i['previous']=='fp' for i in t)==fp
 print(group,items,fp)
print('PASS')
