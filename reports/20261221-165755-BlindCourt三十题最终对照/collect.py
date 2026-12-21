"""Collect paired grade files and audit counts, without publishing prompts or test code."""
from pathlib import Path
import json,hashlib
D=Path(__file__).resolve().parent
R=D.parent/'20261221-160944-BlindCourt源码检索与复杂见证'
def read(p):return json.loads(p.read_text())
def digest(s):return hashlib.sha256(s.encode()).hexdigest()
db=read(R/'.public.json')
keys=read(D/'正式对照抽样-12-21.json')
assert keys==read(R/'正式对照抽样-12-21.json')
for line in (D/'正式对照冻结-12-21.txt').read_text().splitlines():
    h,n=line.split('  ',1)
    assert hashlib.sha256((R/n).read_bytes()).hexdigest()==h
out=[]
for k in keys:
    root=R/'.work'/k
    if not (root/'formal.grade').exists():
        print('pending',k)
        continue
    grades=read(root/'formal.grade')
    assert set(grades)=={'common','self','agent'}
    entry=dict(task=k,repo=db[k]['repo'],benchmark='SG' if '__' in k else 'TE',syntax_fix=k=='0729-002',grades=grades)
    for arm,m in grades.items():
        raw=read(root/(arm+'.json'))
        assert len(raw['events'])==m['calls']
        m.update(code_sha=digest(raw['code']),cached=sum(e.get('cache',False) for e in raw['events']),errors=sum('error' in e for e in raw['events']))
        if arm=='agent':
            a=raw['audit']
            assert a['acceptance_suite']==raw['code']
            entry['agent_audit']={z:a['metrics'][z] for z in ('executed_witnesses','effective_revision','delivery','rollback_count','quarantined_tests')}
            entry['agent_audit']['flags']=sum(bool(v['flagged_issue']) for v in a['witness_verdicts'])
            entry['agent_audit']['edit_attempt']=int(any(x['tool']=='edit_test' for x in a['audit_trace']))
            entry['agent_audit']['edit_pass']=int(any(x['tool']=='edit_test' and x['ok'] for x in a['audit_trace']))
    out.append(entry)
if len(out)==30:
    (D/'配对评分-12-21.json').write_text(json.dumps(out,ensure_ascii=False,indent=2)+'\n')
print(len(out),'paired scores')
