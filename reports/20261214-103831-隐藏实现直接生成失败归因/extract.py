from pathlib import Path
import json,sys,collections
def read(f):return json.loads(Path(f).read_text())
def extract(base):
    res={}
    s=read(base+'/eval_reports/summary.json')
    for line in Path(base+'/differential/all_results.jsonl').read_text().splitlines():
        d=json.loads(line);i=d['instance_id']
        for sid,o in d['per_spec'].items():
            if not o['has_certificate']:continue
            k=i+'_'+sid; a=i+'::local_codex_gpt-6-luna::'+sid
            c=a in s['negative_controls']['cross_spec_firing_certs']
            cov=s['mutant_lines']['per_spec'].get(a,{})
            res[k]=dict(sound=o['valid_cert'] and not c,gold=o['gold_firing'],det=not o['missed'],cross=c,hit=cov.get('mutant'),gHit=cov.get('gold'),gk=o['gold_kind'],mk=o['mutant_kind'])
    assert len(res)==100
    return res
h=extract('h'); v=extract('v')
assert set(h)==set(v)
spec={}
for l in Path('h/eval_tasks.jsonl').read_text().splitlines():
    d=json.loads(l)
    for t in d['surviving_specs']:spec[d['instance_id']+'_'+t['spec']['spec_id']]=t
keys=sorted(k for k in h if not h[k]['sound'])
