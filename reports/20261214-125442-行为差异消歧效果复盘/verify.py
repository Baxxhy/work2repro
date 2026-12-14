import csv,json,math
from collections import Counter
from pathlib import Path
root=Path(__file__).resolve().parent
with (root/'配对核验.csv').open(encoding='utf-8-sig') as f:
    rows=list(csv.DictReader(f))
a=json.loads((root/'ablation.json').read_text())['rows']
def count(rr,s):
    return sum(int(r[s]) for r in rr)
def stats(rr):
    return dict(n=len(rr),**{j+'_'+m: count(rr,j+'_'+m) for j in 'ab' for m in ('sound','det','gold','cross')},
      losses=sum(r['baseline']=='S' and r['trial']!='S' for r in rr),gains=sum(r['baseline']!='S' and r['trial']=='S' for r in rr))
def group(col):
    return {k:stats([r for r in rows if r[col]==k]) for k in sorted({r[col] for r in rows})}
assert len(set(r['key'] for r in rows))==len(rows)==100
assert set(a)=={r['key'] for r in rows if int(r['difference'])}
for r in rows:
    for job in 'ab':
        assert int(r[job+'_sound'])==int(r[job+'_det']=='1' and r[job+'_gold']=='0' and r[job+'_cross']=='0')
    if r['key'] in a:
        x=a[r['key']]
        assert x['none']==[[0,1],1]
        assert len(x['full'][0])==2-int(r['removed']) and x['full'][1]==int(r['unresolved'])
        assert (x['full']!=x['neutral'])==(r['tier'] in ['converged','evidence'])
        assert (x['full']!=x['no_related'])==(r['id']=='66')
        assert (x['full']!=x['text'])==(r['id'] in ('38','54','66'))
assert sum(x['full']!=x['neutral'] for x in a.values())==8
allstats=stats(rows)
assert list(allstats.values())==[100,40,53,13,14,35,55,19,20,14,9]
extra={k:stats([r for r in rows if int(r[k])]) for k in ('applied','difference','removed','unresolved')}
extra['content']=stats([r for r in rows if r['tier'] in ('converged','evidence')])
extra['has_related_input']=count(rows,'related_input')
extra['uses_related']=sum('related_' in r['sources'] for r in rows)
extra['fallback_reasons']=Counter(r['reason'].split()[0] for r in rows if r['tier']=='fallback')
extra['new_fp']=Counter(r['tier'] for r in rows if r['a_gold']=='0' and r['b_gold']=='1')
extra['new_detections']=Counter(r['trial'] for r in rows if r['a_det']=='0' and r['b_det']=='1')
extra['transitions']=Counter(r['baseline']+' to '+r['trial'] for r in rows)
n=allstats['gains']+allstats['losses']
extra['mcnemar_exact_p']=2*sum(math.comb(n,i) for i in range(min(allstats['gains'],allstats['losses'])+1))/2**n
print(json.dumps(dict(total=allstats,metrics=extra,by_tier=group('tier'),by_project=group('project')),ensure_ascii=False,indent=2))
