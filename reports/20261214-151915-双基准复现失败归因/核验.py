"""不依赖本地私有日志的归档一致性校验。"""
from pathlib import Path
import csv,collections,statistics,math,re
p=Path(__file__).resolve().parent
def rows(name):return list(csv.DictReader((p/(name+'.csv')).open()))
def keycounter(items,*keys):return collections.Counter(tuple(r[k] for k in keys) for r in items)
t=rows('套件逐测试项');projects=rows('套件逐项目')
assert len(t)==len(keycounter(t,'task','test'))==6028 and len(projects)==165
assert collections.Counter(r['status'] for r in t)==dict(有效=4803,失败=1224,跳过=1)
for x in t:
    ss=x['runs'].split('/')
    assert len(ss)==3 and int(x['fail_runs'])==sum(v not in ['passed','skipped'] for v in ss)
    assert (ss==['passed']*3)==(x['status']=='有效')
assert sum(x['fail_runs']=='3' for x in t)==1213
assert sum(x['symptom']=='断言与参考结果不一致' for x in t)==1015
assert sum(x['signal']=='exact-output 资源路径' for x in t)==57
assert sum(x['signal']=='退出码比较不符' for x in t)==232
for pr in projects:
    sub=[r for r in t if r['task']==pr['task']]
    assert len(sub)==int(pr['total'])
    assert sum(x['status']=='失败' for x in sub)==int(pr['fail'])>0
    assert sum(x['status']=='有效' for x in sub)==int(pr['valid'])
    assert math.isclose(int(pr['valid'])/len(sub),float(pr['validity']))
    assert math.isclose(int(pr['killed'])/int(pr['mutants']),float(pr['mutation']))
assert len(rows('时间戳断言对照'))==12
q=rows('需求逐任务')
assert len(q)==len(keycounter(q,'task'))==2051
assert collections.Counter(x['batch'] for x in q)==dict(原批次=1738,补跑=313)
u=[x for x in q if not x['excluded']]
assert len(u)==2036 and sum(x['passed']=='1' for x in u)==573
assert sum(x['outcome']!=x['remote_outcome'] for x in q)==2
assert all((x['outcome']=='passed')==(x['remote_outcome']=='passed')==(x['passed']=='1') for x in u)
f=[x for x in u if x['passed']=='0']
assert keycounter(f,'outcome','detail')=={(x['outcome'],x['detail']):int(x['n']) for x in rows('需求失败明细汇总')}
assert sum(x['detail']=='结果比较不符' for x in f)==132
assert sum(x['detail']=='服务无法自动装配' for x in f)==120
ps=rows('需求逐项目')
for pr in ps:
    sub=[x for x in u if x['project']==pr['project'] or pr['project']=='合计']
    assert len(sub)==int(pr['n'])
    assert int(pr['nonpass'])==sum(x['passed']=='0' for x in sub)
    for k in set(x['outcome'] for x in u):
        assert int(pr[k])==sum(x['outcome']==k for x in sub)
assert len(ps)==9 and round(statistics.mean(int(x['passed'])/int(x['n']) for x in ps[:-1])*100,2)==32.34
for doc in p.glob('*.md'):
    for link in re.findall(r'\]\(([^)]+)\)',doc.read_text()):
        if not link.startswith('https://'):assert (p/link).exists(),link
for f in p.iterdir():
    if f.is_file():
        assert not re.search(r'AKIA[A-Z0-9]{16}|ghp_[a-zA-Z0-9]{30}|github_pat_[A-Za-z0-9_]{30}|sk-[a-zA-Z0-9]{30}|BEGIN [A-Z ]*PRIVATE KEY|/roo[t]/|[\w.%+-]+@[\w.-]+\.[a-zA-Z]{2,}',f.read_text()),f.name
print('PASS 165 suites / 6028 tests / 2051 merged predictions / 2036 scored / 1463 nonpass / links and credential patterns')
