import json,csv
from pathlib import Path
D=Path(__file__).resolve().parent
rows=list(csv.DictReader((D/'十题与补验-12-21.csv').open(encoding='utf-8-sig')))
samples=json.loads((D/'逐版证据-12-21.json').read_text())
assert len(rows)==len({r['repo'] for r in rows})==11
assert len(samples)==16
latest={}
for a in samples:
    if a['task'] in latest:assert a['initial']==latest[a['task']]['initial']
    latest[a['task']]=a
    assert a['calls']<=8
    if a['phase']=='quick':
        r=next(r for r in rows if r['task']==a['task'])
        assert int(r['old_strict'])==a['initial']['strict'] and int(r['strict'])==a['final']['strict']
assert sum(int(r['calls']) for r in rows[:10])==42
assert sum(int(r['strict']) for r in rows[:4])==4
assert sum(int(r['strict']) for r in rows[4:10])==0
assert not json.loads((D/'准入结果-12-21.json').read_text())['go']
for g in ['control','failure','diagnostic']:
    x=[a for a in latest.values() if a['group']==g]
    print(g,len(x),sum(a['final']['strict'] for a in x),sum(a['unique_requests'] for a in x),sum(len(a['final']['failed']) for a in x if 'f2p' in a['final']))
for a in samples:
    if a['phase']!='quick':print(a['task'],a['phase'],a['final']['strict'],len(a['final']['failed']),a['calls'],a['edit'])
