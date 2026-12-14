"""Replay stripped logical fragments, without benchmark sources or model access."""
from pathlib import Path
import json
import z3
import difference
def read(n):return json.loads(Path(n).read_text())
def verify(formulas,ablation):
 count=0
 for key,p in formulas.items():
    plan=dict(variables=p['variables'],common=p['common'],domain=p['domain'],candidates=[{'constraint':x} for x in p['options']])
    y=next(x['name'] for x in p['variables'] if x['role']=='out')
    variants={'full':p['facts'],'none':[],'neutral':[{'source':'neutral','constraint':['=',y,y]}],
              'no_related':[f for f in p['facts'] if not f['source'].startswith('related')],
              'text':[f for f in p['facts'] if f['source']=='target']}
    for name,ev in variants.items():
        # Input evidence was filtered by the original solver. Only compare logical effects here.
        r=difference.analyze(dict(plan=plan,sources={x['source']:'ok' for x in ev},evidence=[dict(x,quote='ok') for x in ev]))
        assert [r['kept'],len(r['unresolved'])]==ablation['rows'][key][name],(key,name)
        count+=1
 print('verified',count,'checks')
if __name__=='__main__':
 verify(read('公式摘录.json'),read('ablation.json'))
