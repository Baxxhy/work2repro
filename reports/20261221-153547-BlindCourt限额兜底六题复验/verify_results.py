from pathlib import Path
import csv,json
root=Path(__file__).resolve().parent
rows=list(csv.DictReader((root/'六题复测-12-21.csv').open(encoding='utf-8-sig')))
e=json.loads((root/'核对明细-12-21.json').read_text())
assert len(rows)==len(e)==len(set(x['repo'] for x in rows))==6
for r,a in zip(rows,e):
    assert a['task']==r['task'] and a['initial']==a['final']
    assert int(r['yes'])+int(r['no'])==len(a['probes'])
    assert int(r['calls'])==a['calls'] and int(r['steps'])<=8
    assert int(r['delivered']) and r['old_strict']==r['strict']
    assert not int(r['edited']) and not int(r['effective'])
assert sum(int(r['strict']) for r in rows)==4
assert sum(bool(a['probes']) for a in e)==4
assert sum(a['calls']+a['unused_warm'] for a in e)==31
assert json.loads((root/'准入结果-12-21.json').read_text())==dict(delivery=True,budget=True,probe=True,edit=False)
print('6 tasks verified. 30-task comparison not authorized by gate.')
