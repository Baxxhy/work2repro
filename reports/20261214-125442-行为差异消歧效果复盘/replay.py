"""Replay recorded formulas only, no target code, no API calls."""
import json,sys
from pathlib import Path
from collections import Counter
import z3
import difference
# Increase only the diagnostic time limit, keeping the original algorithm and files intact.
orig_set=z3.Solver.set
def slower(self,*a,**kw):
    if kw.get('timeout')==350:kw['timeout']=4000
    return orig_set(self,*a,**kw)
z3.Solver.set=slower
analyze=difference.analyze
read=lambda p: json.loads(p.read_text())
def state(res):
    return [res['kept'],len(res['unresolved'])]
def replay(k):
    d=read(k/'decision.json')
    if not d.get('applied') or not any(not pair['equivalent'] for pair in d['comparisons']):return
    p=d['plan'];sources=read(k/'public_input.json')['sources']
    def check(rows):
        return state(analyze(dict(plan=p,sources=sources,evidence=rows)))
    ev=d['grounded']
    results={'full':check(ev),'text':check([r for r in ev if r['source']=='target']),
             'no_related':check([r for r in ev if not r['source'].startswith('related')]),
             'none':check([])}
    # A tautological output constraint enables the built-in feasibility check without adding knowledge.
    y=next(x['name'] for x in p['variables'] if x['role']=='out')
    sources['neutral']='same'
    results['neutral']=check([dict(source='neutral',quote='same',constraint=['=',y,y])])
    assert results['full']==state(d),k
    return results
a={}
for k in sorted(Path('decisions').iterdir()):
 r=replay(k)
 if r:a[k.name]=r
print(json.dumps(dict(z3=z3.get_version_string(),rows=a),indent=2))
