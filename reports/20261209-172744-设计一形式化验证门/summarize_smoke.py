"""Export aggregate evidence and paired subset scores without model transcripts."""
from collections import Counter
import json
from pathlib import Path
import sys

base,job=map(Path,sys.argv[1:])
rows=json.loads((job/'smoke24/summary.json').read_text())
tag='local_codex_gpt-6-luna'
def outcomes(run):
    report=json.loads((run/'eval_reports/per_baseline.json').read_text())[tag]
    cross=set(report['negative_controls']['cross_spec_firing_certs'])
    result={}
    for line in (run/'differential/all_results.jsonl').read_text().splitlines():
        row=json.loads(line); instance=row['instance_id']
        for spec,v in row['per_spec'].items():
            fired='::'.join((instance,tag,spec)) in cross
            result[instance+'_'+spec]=dict(scorable=v['valid_cert'] is not None,
                 detected=v['missed'] is False,fp=v['gold_firing'] is True,
                 cross=fired,sound=v['valid_cert'] is True and not fired)
    return result
old=outcomes(next((base/'output/runs').iterdir()))
new=outcomes(next((job/'smoke-replay/runs').iterdir()))
selected={r['case'] for r in rows}
assert len(rows)==len(selected)==24 and selected<=new.keys()
assert all(not v['scorable'] for k,v in new.items() if k not in selected)
scores={}; cases=[]
for row in rows:
    stem=row['case']
    assert old[stem]['fp'] if row['group']=='fp' else old[stem]['sound']
    a=old[stem]; b=new[stem]
    cases.append(dict(case=stem,group=row['group'],before=a,after=b,
                  encodable=row['z3_encodable_rules'],checked=row['z3_checked_asserts'],
                  divergence=sum(f['phase']=='interpretation' for f in row['z3_sat_counterexamples']),
                  overconstraint=sum(f['phase']=='assert' for f in row['z3_sat_counterexamples']),
                  counterfactual_flags=len(row['counterfactual_flags']),modified=row['modified_flag'],
                  fallback=row['fallback_reason'],diff=row['diff']))
    if not row['modified_flag']: assert a==b and not row['diff']
for group in ('fp','sound','all'):
    selected=[r for r in cases if group=='all' or r['group']==group]
    scores[group]={arm:{k:sum(r[arm][k] for r in selected) for k in selected[0][arm]}
                   for arm in ('before','after')}
    scores[group]['stats']={k:sum(r[k] for r in selected) for k in ('encodable','checked','divergence','overconstraint','counterfactual_flags','modified')}
print(json.dumps(dict(scores=scores,projects=dict(Counter(r['case'].split('.')[0] for r in cases)),
                      replay=json.loads((job/'smoke-replay/score.json').read_text()),cases=cases),indent=2))
