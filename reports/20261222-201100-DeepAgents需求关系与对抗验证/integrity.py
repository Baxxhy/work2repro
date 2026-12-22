import json,collections,hashlib
from pathlib import Path
from summary import dump,read,keys,arms,meta
def check():
    records=[]
    for k in keys:
        for a in ['.laws','.reader']+arms:
            p=Path(a,k) if a.startswith('.') else Path('.runs',a,k)
            calls=list(p.glob('calls/*/request.json'));ack=0;returns=0;retry=0
            used=collections.Counter()
            for c in calls:
                d=read(c)
                assert d['model']=='gpt-6-luna' and d['reasoning_effort']=='medium'
                cf=c.parent/'rpc.log'
                if cf.exists() and cf.stat().st_size:
                    m=json.loads(cf.read_text().splitlines()[0])
                    assert m=={'model':'gpt-6-luna','reasoningEffort':'medium'}
                    ack+=1
                if (c.parent/'result.json').exists():returns+=1
                if (c.parent/'transport.json').exists():retry+=1
                events=c.parent/'events.jsonl'
                if events.exists():
                    for r in map(json.loads,events.open()):
                        if r['type']=='turn.completed':used.update(r['usage'])
            records.append(dict(**meta(k,a),requests=len(calls),ack=ack,returns=returns,transport=retry,inputs=used['input_tokens'],outputs=used['output_tokens'],cache=used['cached_input_tokens']))
    dump('model_audit',records)
    print('request ack success retry',*[sum(r[f] for r in records) for f in ('requests','ack','returns','transport')])
    src='\n'.join(Path(s).read_text() for s in ('blind.py','reader.py','relations.py','audit_again.py','extend.txt'))
    repos=set(r['repository'].replace('__','/').split('/')[-1] for r in read(Path('manifest.json')))
    print('method literal matches',[(x,src.count(x)) for x in set(keys)|repos|{'SpecGuardBench','TestExplora','build_cases','check_case'} if x.lower() in src.lower()])
if __name__=='__main__':check()
