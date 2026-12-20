from pathlib import Path
import csv,collections
d=Path(__file__).parent
def load(file):
 with (d/(file+'-12-20.csv')).open() as f:return list(csv.DictReader(f))
items=load('任务明细')
assert len(items)==len({x['task'] for x in items})==517
assert len({x['repo'] for x in items})==163
assert collections.Counter(r['split'] for r in items)=={'1':267,'2':250}
assert collections.Counter(r['source'] for r in items)=={'baseline':487,'retry1':17,'other':13}
assert sum(x['replay']=='taskiq' for x in items)==3
assert len({(r['pr'],r['repo']) for r in items})==330
pr=load('逐PR')
assert len(pr)==1320
for s in load('指标'):
 scope=s['scope']
 group=[r for r in pr if r['scope']==scope]
 assert len(group)==330
 for row in group:
  eligible=[x for x in items if (x['repo'],x['pr'])==(row['repo'],row['pr']) and (not scope.startswith('first') or x['source']!='retry1')]
  pre='' if scope.endswith('fixed') else 'before_'
  def total(k):return sum(int(x[pre+k]) for x in eligible)
  assert int(row['cases'])==total('cases') and int(row['passed'])==total('passed')
  assert int(row['flips'])==total('f2p_cases') and int(row['detected'])==int(total('f2p_cases')>0)
  assert int(row['paired'])==sum(int(x[pre+'cases'])>0 for x in eligible)
  assert 0<=int(row['ec_hit'])<=int(row['entry']) and 0<=int(row['cfg_hit'])<=int(row['change'])
  assert int(row['strict'])==int(row['paired']==row['expected'] and total('f2p_cases')>0 and total('errors')==0 and total('passed')==total('cases'))
 def S(k):return sum(int(r[k]) for r in group)
 assert int(s['tasks'])==S('paired') and int(s['cases'])==S('cases')
 assert round(100*S('passed')/S('cases'),4)==float(s['HP'])
 assert round(100*S('detected')/330,4)==float(s['F2P'])
 assert round(S('cases')/517,4)==float(s['Num'])
 for k,den,num in [('EC','entry','ec_hit'),('CFG','change','cfg_hit')]:
  assert round(100*sum(int(r[num])/max(int(r[den]),1) for r in group)/330,4)==float(s[k])
 print(scope,s['tasks'],s['cases'],s['HP'],s['F2P'],s['EC'],s['CFG'],s['Num'],'OK')
print('517 tasks, 330 PRs, 163 projects, 4 cohorts verified')
