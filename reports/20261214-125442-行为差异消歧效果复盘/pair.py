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
            res[k]=dict(sound=bool(o["valid_cert"]) and not c,gold=o['gold_firing'] is True,det=o['missed'] is False,cross=c,hit=cov.get('mutant'),gHit=cov.get('gold'),gk=o['gold_kind'],mk=o['mutant_kind'])
    assert len(res)==100
    return res
h=extract('h'); v=extract('b')
assert set(h)==set(v)
spec={}
for l in Path('h/eval_tasks.jsonl').read_text().splitlines():
    d=json.loads(l)
    for t in d['surviving_specs']:spec[d['instance_id']+'_'+t['spec']['spec_id']]=t
from collections import Counter
keys=sorted(h)
dec={p.parent.name:read(p) for p in Path('decisions').glob('*/decision.json')}
def multi(d):return len(d.get('plan',{}).get('candidates',[]))>1
def diff(d):return any(not p['equivalent'] for p in d.get('comparisons',[]))
def group(d):
 if not d['applied']:return 'fallback'
 if not multi(d):return 'single'
 if not diff(d):return 'equiv'
 if d['unresolved']:return 'partial' if d['removed'] else 'open'
 return 'removed' if d['removed'] else 'converged'
def summary(kk):
 return len(kk),*[sum(h[k][m] for k in kk) for m in ('sound','det','gold','cross')],*[sum(v[k][m] for k in kk) for m in ('sound','det','gold','cross')],sum(h[k]['sound'] and not v[k]['sound'] for k in kk),sum(v[k]['sound'] and not h[k]['sound'] for k in kk)
