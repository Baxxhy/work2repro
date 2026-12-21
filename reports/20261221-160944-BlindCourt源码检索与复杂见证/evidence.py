from pathlib import Path
import hashlib,csv,json
D=Path(__file__).resolve().parent
out=[]
for suffix,name in [('quick',''),('second','修订后'),('pair','双向核验')]:
    for row in csv.DictReader((D/(name+'十题与补验-12-21.csv')).open(encoding='utf-8-sig')):
        f=D/'.work'/row['task']/(row['mode']+'-'+suffix+'.json')
        a=json.loads(f.read_text())
        g=json.loads(f.with_suffix('.grade').read_text())
        assert hashlib.sha256(f.read_bytes()).hexdigest()==g['hash']
        v=a['verification']
        result=dict(task=row['task'],phase=suffix,group=row['group'],calls=len(a['events']),cached=sum(e.get('cache',False) for e in a['events']),
            locations=v['source_locations'],span=v['span'],explore=list(v['quarantine']),errors=v['extension_errors'],
            edits=[h['summary'] for h in a['audit_trace'] if h['tool']=='edit_test'],rollbacks=a['rollbacks'],
            probes=[{k:t[k] for k in ('witness_id','witness_kind','test_name','assertion_passed','flagged_issue')}for t in a['witness_verdicts']if t['assertion_passed']is not None])
        for tag in ['draft','code']:
            result[tag]=dict(**g[tag],sha256=hashlib.sha256(a[tag].encode()).hexdigest())
            raw=f.with_suffix('.'+('draft' if a[tag]==a['draft'] else tag)+'.raw')
            data=json.loads(raw.read_text())
            vals=data['gold'] if row['mode']=='masked' else data['head']['result']
            result[tag]['items']=len(vals['items'])
            result[tag]['failures']=[n for n,t in vals['items'].items() if t[0]!='pass']
        out.append(result)
(D/'逐轮证据-12-21.json').write_text(json.dumps(out,ensure_ascii=False,indent=1)+'\n')
