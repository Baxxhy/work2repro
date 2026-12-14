"""Offline analysis. Run with cwd containing h/ v/ detail.jsonl targets.jsonl."""
from extract import h,v,keys,spec
import csv,hashlib,json,re
from pathlib import Path
folder=Path(__file__).resolve().parent
labels={}
for line in (folder/'归因标注.tsv').read_text().splitlines():
    n,tag,note=line.split('\t')
    labels[keys[int(n)]]=(int(n),tag,note)
data=dict(map(json.loads,open('detail.jsonl')))
bindings={(m,k):' '.join(t) for m,k,t in map(json.loads,open('targets.jsonl'))}
assert set(data)==set(h)==set(v) and set(labels)==set(keys)
assert len(bindings)==200 and len(set(spec[k]['case_contract'] for k in h))==1
def driver(p):
    return json.loads(p[2].split('__FACTORY_ORACLE_DRIVER_RESULT__')[-1])
def simple(o,prefix):
    return {prefix+'_'+key:o[key] for key in ['sound','gold','det','cross','hit','gk','mk']}
def row(k):
    d=data[k]
    s=spec[k]['spec']
    funs=[m['function'] for m in s['code_mapping'] if m['function']!='module-level import']
    idx,tag,note=labels.get(k,('', '达标',''))
    r=dict(id=k,repo=k.split('.')[0],n=idx,group=tag,note=note,
           mapping=' / '.join(dict.fromkeys(funs)),hidden_target=bindings['h',k],visible_target=bindings['v',k],
           mentions_leaf=any(re.search(r'\b'+re.escape(m.split('.')[-1])+r'\b',s['text']) for m in funs),
           **simple(h[k],'h'),**simple(v[k],'v'))
    if not d:return r
    proofs=d['proof']
    assert proofs['mutant'][0]==h[k]['mk']
    if 'gold' in proofs:assert proofs['gold'][0]==h[k]['gk']
    r['test_sha256']=hashlib.sha256(d['code'].encode()).hexdigest()
    r['patch_sha256']=hashlib.sha256(spec[k]['mutant_patch'].encode()).hexdigest()
    for state,p in proofs.items():
        if state not in ['gold','mutant']:continue
        outcome=driver(p)
        for field in ['cases_seen','cases_failed','first_failure_index','cases_truncated_by_budget']:
            r[state+'_'+field]=outcome[field]
    r['control_failures']=' '.join(f"{s}={driver(p)['first_failure_index']}" for s,p in proofs.items()
        if s.startswith('control') and p[0]=='assertion')
    return r
rows=[row(k) for k in keys+sorted(set(h)-set(keys))]
with (folder/'逐题核验.csv').open('w',encoding='utf-8-sig',newline='') as out:
    w=csv.DictWriter(out,fieldnames=list(dict.fromkeys(k for r in rows for k in r)),lineterminator='\n')
    w.writeheader()
    w.writerows(rows)
