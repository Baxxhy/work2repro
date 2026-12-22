import csv,json,hashlib,collections,math
from pathlib import Path
def rows(n):
    with open(n+'.csv',encoding='utf-8-sig') as f:return list(csv.DictReader(f))
def exact(w,l):
    return min(1,2*sum(math.comb(w+l,i) for i in range(min(w,l)+1))/2**(w+l))
ids=Path('sample.txt').read_text().split()
assert len(ids)==len(set(ids))==40
assert set(ids)=={r['task_id'] for r in json.load(open('manifest.json'))}
results=rows('results')
assert len(results)==400
hashes=json.load(open('suite_hashes.json'))
idx={}
for r in results:
    a,k,v=r['arm'],r['task'],r['version']
    assert hashes[k][a+'_'+v]==r['sha']
    if a!='Seed_B1' and v=='draft':assert r['sha']==hashes[k]['Seed_B1_final']
    assert int(r['strict'])==int(all(int(r[x]) for x in ('pair','clean','hit')) and not int(r['spill']))
    idx[a,k,v]=r
assert len(idx)==400
for q in rows('paired_comparison'):
    a=q['source'];v='draft' if a.endswith('_draft') else 'final'
    a=a.removesuffix('_draft')
    delta=[int(idx[q['dest'],k,'final'][q['metric']])-int(idx[a,k,v][q['metric']]) for k in ids if idx[a,k,v]['bench']==q['bench']]
    w,l=delta.count(1),delta.count(-1)
    assert len(delta)==20 and int(q['wins'])==w and int(q['losses'])==l and int(q['ties'])==20-w-l
    assert abs(float(q['exact_p'])-exact(w,l))<1e-10
print('40 tasks, 160 equal drafts, all paired deltas verified')
