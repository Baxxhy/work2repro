from pathlib import Path as P
from collections import Counter
import csv,re
from labels import labels
root=P(__file__).resolve().parent
def read(f):
    with f.open() as fp:return list(csv.DictReader(fp))
r=read(root/'逐条归因-12-20.csv')
assert len(r)==len({x['task'] for x in r})==59
previous=root.parent/'20261220-055712-TestExplora补跑核验'/'任务核验-12-20.csv'
old={a['task']:a for a in read(previous) if a['status']=='other'}
assert set(old)==set(labels)=={a['task'] for a in r}
for a in r:
    k=a['task']
    assert (a['primary'],a['original_finding'],a['retry_finding'])==labels[k]
    assert old[k]['project']==a['project'] and old[k]['blocker']==a['previous_blocker']
    assert all(re.fullmatch('[a-f0-9]{64}',a[x]) for x in ['evidence_sha256','test_sha256','prompt_sha256'])
    assert all(not v.startswith(('=','+','-','@')) for v in a.values())
groups=Counter(a['primary'] for a in r)
print('任务数',len(r),'项目数',len({a['project'] for a in r}))
for group,n in groups.most_common():
    c=Counter(a['project'] for a in r if a['primary']==group)
    print(group,n,round(100*n/len(r),2),len(c),c.most_common(3))
print('证据类型',Counter(a['method'] for a in r))
print('旧版无可评分用例而新版有用例',[(x['task'],x['head']) for x in r if x['head_pass']])
print('前次归档的导入失败',Counter(a['primary'] for a in r if a['previous_blocker']=='导入失败'))
assert sum(a['method']=='双版本独立回放' for a in r)==43
assert sum(a['diagnostic']=='unresolved' for a in r)==4
assert groups=={'生成测试':28,'提示词或任务设计':18,'前后版本接口差异':4,'测试与实现共同触发':4,'运行环境':2,'环境迹象未复跑':3}
assert {a['task'] for a in r if a['head_pass']}=={'0038-000','0900-000','0782-000','0841-000','1173-000','1173-001'}
print('通过')
