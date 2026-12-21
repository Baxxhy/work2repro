from pathlib import Path
import csv,json,hashlib
root=Path(__file__).resolve().parent
rows=list(csv.DictReader((root/'六题复测-12-21.csv').open(encoding='utf-8-sig')))
out=[]
for row in rows:
    folder=root/'.work'/row['task']
    f=folder/(row['mode']+'-quick.json')
    a=json.loads(f.read_text())
    assert json.loads(f.with_suffix('.grade').read_text())['hash']==hashlib.sha256(f.read_bytes()).hexdigest()
    executed=[v for v in a['witness_verdicts'] if v['assertion_passed'] is not None]
    files={p.stem for p in folder.glob('?'*64+'.json')}
    events=a['events']
    assert all("error" not in e for e in events)
    extra=len(files-{e['prompt'] for e in events})
    h=lambda s:hashlib.sha256(s.encode()).hexdigest()
    out.append(dict(task=row['task'],initial=h(a['draft']),final=h(a['code']),calls=len(events),unused_warm=extra,
        edit=[x['summary'] for x in a['audit_trace'] if x['tool']=='edit_test'],rollback=a['rollbacks'],
        probes=[{k:v[k] for k in ('witness_id','test_name','witness_kind','assertion_passed','flagged_issue')} for v in executed],
        unverified=a['verification']['unverified'],python_checks=a['verification']['python_checks']))
(root/'核对明细-12-21.json').write_text(json.dumps(out,ensure_ascii=False,indent=2)+'\n')
