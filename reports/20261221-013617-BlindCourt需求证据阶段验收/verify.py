import json,hashlib,csv
from pathlib import Path as P
def load(n):return json.loads(P(n+'-12-21.json').read_text())
for f,h in [('audit','e4119e115a07cf94b3442f7f36c16708b8d5ad04936e9c8bdd8cd43d9ebaa732'),('challenge','a4c43db54766d59864653de94146f96e09940f274c09a3e4135d90978742b4e2')]:
 assert hashlib.sha256(P(f+'.py').read_bytes()).hexdigest()==h
assert P('challenge.py').read_text().replace('from blindcourt.referee import _extract_test_bodies\n','')==P('compatible.py').read_text()
s=P('单元测试-12-21.txt').read_text()
assert 'Ran 9 tests' in s and s.strip().endswith('OK')
assert len(load('旧审计')['tests'])==18 and all(x['meets'] for x in load('旧审计')['tests'])
print('unit=9/9 audit=18/18')
for name,z,score in [('固定复验',True,20),('默认复验',False,19)]:
 d=load(name);assert d['z3']==z and len(d['tests'])==20
 assert sum(x['meets'] for x in d['tests'])==score
 print(name,score,'/20', [x['title'] for x in d['tests'] if not x['meets']])
assert load('求解诊断')['overbroad_backing']['state']=='unknown'
assert load('默认诊断')['overbroad_backing']['state']=='must_accept'
rows=list(csv.DictReader(open('逐题接口-12-21.csv')))
assert len(rows)==30 and len({r['repo'] for r in rows})==20
assert sum(r['factory']==r['guard_recognizes']=='1' for r in rows)==15
te=list(csv.DictReader(open('参数核对-12-21.csv')))
assert len(te)==248 and sum(t['group']=='unsupported' for t in te)==140
assert sum(t['previous']=='fp' for t in te)==35 and sum(t['previous']=='fp' and t['group']=='unsupported' for t in te)==15
print('SG recognized=15/15 TE unsupported=140/248 previous fp in unsupported=15/35')
a=load('补充接入')['tests']
assert len(a)==12 and sum(t['meets'] for t in a)==5
assert a[-1]['detail']['rewrites']==1
print('integration',sum(t['meets'] for t in a),'/',len(a),[t['name'] for t in a if not t['meets']])
print('PASS')
