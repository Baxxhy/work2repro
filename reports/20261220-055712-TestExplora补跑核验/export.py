"""Run from the local TestExplora experiment root, using the saved evaluation records."""
from pathlib import Path as P
from collections import Counter
import csv,json,hashlib
out=P(__file__).resolve().parent
def load(p):return json.loads(P(p).read_text())
base=load('fix4/live/outcomes.json')['tasks']
reruns=load('fix4/live/all-retries.json')
docs=load('data.json')
metrics=load('fix4/coverage/runtime-metrics.json')
assert reruns['pending']==0 and len(base)==2389
def reason(k,t):
    if k in reruns['excluded']:return '安全范围排除'
    if k in ['0038-000','0900-000']:return 'Python 2 与 3 不兼容'
    if k in ['0456-000','0456-001','0457-000']:return 'Pydantic 两代接口冲突'
    if k=='0891-001':return '非 Linux 扩展'
    if k in ['1201-000','1340-000']:
        assert "'request' is a reserved name" in P(f'fix4/remaining-resampled/{k}/base.log').read_text()
        return 'pytest 保留参数名'
    if t['group']=='partial':
        assert any('+++ Timeout' in p.read_text() for p in P(f'fix4/partial-resampled/{k}').glob('*.log'))
        return '执行超时'
    if k in ['0228-000','0253-002','0742-000','1200-000']:return '语法错误'
    if k=='1425-004':return '无文档且未产出测试'
    if 'NameError' in t['reason']:return '名称未定义'
    if 'ImportError' in t['reason'] or 'ModuleNotFoundError' in t['reason']:return '导入失败'
    assert 'TypeError' in t['reason'] or 'AttributeError' in t['reason'],k
    return '接口参数或属性不匹配'
data=[]
for k,v in sorted(base.items()):
    idx=int(k[:4])
    t=reruns['tasks'].get(k,{})
    fx=reruns['external_fixture_diagnostics'].get(k)
    if v['state']=='baseline':kind='baseline';path=v['score']
    elif t.get('state')=='paired':kind='retry1';path=t['score']
    elif 'later_retry' in t:kind='retry2';path=t['later_retry']['score']
    elif fx:kind='fixture';path=str(P(fx['audit']).parent/'score.json')
    else:kind='other';path=None
    n=passed=total=flip=0
    digest=''
    if path:
        obj=load(path)
        assert obj['pr']==idx
        names=obj['base'].keys() & obj['head'].keys()
        assert names
        n=len(names)
        total=len(obj['head'])
        passed=sum(x=='pass' for x in obj['head'].values())
        flip=sum(obj['base'][x]=='fail' and obj['head'][x]=='pass' for x in names)
        digest=hashlib.sha256(P(path).read_bytes()).hexdigest()
    data.append(dict(task=k,project=docs[idx]['repo'],pr_index=idx,status=kind,original_diagnostic=v['state'],retry_group=t.get('group',''),fixture_pairs=fx['pairs'] if fx else 0,matched=n,head=total,passed=passed,fail_to_pass=flip,blocker=reason(k,t) if not path else '',score_sha256=digest))
with (out/'任务核验-12-20.csv').open('w',newline='') as f:
    w=csv.DictWriter(f,fieldnames=list(data[0]),lineterminator="\n")
    w.writeheader();w.writerows(data)
print(Counter(r['status'] for r in data))
print(Counter(r['blocker'] for r in data if r['blocker']))
for group in [['baseline'],['retry1','retry2'],['other']]:
    c=Counter(r['project'] for r in data if r['status'] in group)
    print(group,len(c),c.most_common(7))
