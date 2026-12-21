import json,hashlib,csv
from pathlib import Path
D=Path(__file__).resolve().parent
rows=list(csv.DictReader((D/'十题与补验-12-21.csv').open(encoding='utf-8-sig')))
out=[]
for r in rows:
    folder=D/'.work'/r['task']
    for phase in ['quick','route','retry','final']:
        f=folder/(r['mode']+'-'+phase+'.json')
        if not f.exists():continue
        a=json.loads(f.read_text())
        grade=json.loads(f.with_suffix('.grade').read_text())
        assert grade['hash']==hashlib.sha256(f.read_bytes()).hexdigest()
        def stats(tag):
            t=grade[tag]
            if tag=='code' and a['draft']==a['code']:tag='draft'
            raw=json.loads(f.with_suffix('.'+tag+'.raw').read_text())
            data=raw['gold'] if r['mode']=='masked' else raw['head']['result']
            return dict(**t,items=len(data['items']),failed=[name for name,v in data['items'].items() if v[0]!='pass'],collection=bool(data['collection']),sha256=hashlib.sha256(a[tag].encode()).hexdigest())
        v=a['verification']
        out.append(dict(task=r['task'],phase=phase,repo=r['repo'],group=r['group'],calls=len(a['events']),unique_requests=len(list(folder.glob('?'*64+'.json'))),initial=stats('draft'),final=stats('code'),
            quarantine=sorted(v['quarantine']),raises=v['raises_route'],types=[c['input_type'] for c in a['partition']['must_hold']],edit=[x['summary'] for x in a['audit_trace'] if x['tool']=='edit_test'],rollbacks=a['rollbacks'],delivery=a['metrics']['delivery'],probes=a['metrics']['executed_witnesses'],flags=[v['flagged_issue'] for v in a['witness_verdicts'] if v['flagged_issue']]))
(D/'逐版证据-12-21.json').write_text(json.dumps(out,indent=2,ensure_ascii=False)+'\n')
