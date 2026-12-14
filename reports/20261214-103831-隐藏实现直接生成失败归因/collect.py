from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import sys,json
root=Path('native-lite-20261208-190403-aligned/output/runs/2026-12-08__11-09-15__hidden-lite100')
vis=Path('visible-matched-20261208-220559/output/runs/2026-12-08__14-05-15__visible-matched-lite100')
model='local_codex_gpt-6-luna'
def read(p):
    return json.loads(p.read_text())
def code(r,k):
    c=read(r/'baseline_output'/model/(k+'.json'))['certificates']
    return next(iter(c.values()))['code']
cross=set(read(root/'eval_reports/summary.json')['negative_controls']['cross_spec_firing_certs'])
files=list((root/'proof_results'/model).glob('*.json'))
def get(x):
    k,sound,fp,cf=x
    record={}
    if not sound:
        record['code']=code(root,k)
        record['proof']={}
        for f in files:
            if not f.stem.startswith(k+'_'):continue
            state=f.stem[len(k)+1:]
            if (state=='mutant' or fp or cf):
                d=read(f)
                record['proof'][state]=[d['kind'],d.get('error'),str(d.get('proof_output',''))[-1300:],(d.get('coverage') or {}).get('mutant_lines')]
    return k,record
work=[]
for line in (root/'differential/all_results.jsonl').read_text().splitlines():
    d=json.loads(line); i=d['instance_id']
    for s,o in d['per_spec'].items():
        if not o['has_certificate']:continue
        cf='::'.join([i,model,s]) in cross
        work.append((i+'_'+s,o['valid_cert'] and not cf,o['gold_firing'],cf))
assert len(work)==100
with ThreadPoolExecutor(8) as pool:
    for item in pool.map(get,work):
        print(json.dumps(item),flush=True)
