from pathlib import Path
import json,csv,hashlib
root=Path(__file__).resolve().parent
f=json.loads((root/'frozen.json').read_text())
with (root/'results.csv').open(encoding='utf-8-sig') as h:
    rows=list(csv.DictReader(h))
assert len(rows)==len(f)==12 and {r['slot'] for r in rows}==set(f)
counts=[0]*4
for r in rows:
    p=root/'cases'/r['case']
    d=json.loads((p/'evidence.json').read_text())
    assert d['slot']==r['slot']
    for a,m in d['scores'].items():
        assert hashlib.sha256((p/(a+'.py')).read_bytes()).hexdigest()==f[r['slot']][a]
        for k in ('faith','detect','gold','cross','broken'):
            assert int(r[a+'_'+k])==m[k]
        assert int(r[a+'_alarm'])==(m['gold'] or m['cross'])
        cost=sum(v['input']-v['cached']+v['output'] for v in m.get('costs',[]))
        assert cost==int(r[a+'_extra']) and cost+d['scores']['A']['net']==int(r[a+'_net'])
    for t in d['trials'].values():
        for i,v in enumerate([1,t['valid'],t['reviewed_valid'],t['fixed']]):
            counts[i]+=v
assert counts==[33,4,3,3]
for a in 'ABC':
    values=[sum(int(r[a+'_'+k]) for r in rows) for k in ('faith','detect','alarm','broken','extra')]
    recovered=sum(r['A_faith']=='0' and r[a+'_faith']=='1' for r in rows)
    regressed=sum(r['A_faith']=='1' and r[a+'_faith']=='0' for r in rows)
    assert values+[recovered,regressed]==dict(A=[3,6,6,0,0,0,0],B=[4,9,6,1,426170,1,0],C=[3,6,6,0,422330,0,0])[a]
    print(a,values,recovered,regressed)
print('OK',counts)
