from pathlib import Path
import csv,json
D=Path(__file__).resolve().parent
data=json.loads((D/'逐轮证据-12-21.json').read_text())
assert len(data)==33
for suffix,name in [('quick',''),('second','修订后'),('pair','双向核验')]:
    r=[x for x in data if x['phase']==suffix]
    c=list(csv.DictReader((D/(name+'十题与补验-12-21.csv')).open(encoding='utf-8-sig')))
    assert len(r)==len(c)==len(set(row['repo'] for row in c))==11
    for row,x in zip(c,r):
        assert row['task']==x['task'] and len(x['probes'])==int(row['yes'])+int(row['no'])
        assert int(row['strict'])==x['code']['strict'] and int(row['calls'])==x['calls']<=8
        assert len(x['locations'])<=50
        assert len({t['draft']['sha256'] for t in data if t['task']==x['task']})==1
    assert [x['draft']['strict'] for x in r]==[1]*4+[0]*7
    kept=sum(len(set(x['draft'].get('f2p',[]))&set(x['code'].get('f2p',[]))) for x in r[:10])
    gate=dict(kept=kept,retained=sum(x['code']['strict']for x in r[:4]),recovered=sum(x['code']['strict']for x in r[4:10]),probed=sum(bool(x['probes'])for x in r[4:10]))
    gate['go']=gate['kept']==12 and gate['retained']==4 and gate['recovered']>=2 and gate['probed']>=3
    assert json.loads((D/(name+'准入结果-12-21.json')).read_text())==gate
    print(suffix,gate,'calls, cache:',sum(x['calls'] for x in r[:10]),sum(x['cached'] for x in r[:10]))
assert gate['go']
ids=json.loads((D/'正式对照抽样-12-21.json').read_text())
assert len(set(ids))==30 and sum('__' in k for k in ids)==15 and not set(ids)&{x['task']for x in data}
