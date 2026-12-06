"""Score stable flips and the exit-only baseline at the trial-by-obligation unit."""
import argparse
from collections import Counter, defaultdict
import csv
import json
from pathlib import Path

from unified import OLD_CASES, NEW_CASES, NATIVE_FOLDERS


def by_stage(trial):
    out=defaultdict(list)
    for row in trial['probes']:
        out[row['build'], row['case']].append(row)
    assert len(out)==16 and all(len(group)==3 for group in out.values())
    return out


def source_evidence(base):
    qp,np,gp=(base / p for p in NATIVE_FOLDERS)
    q=json.loads((qp/'逐次夹具结果-12-07.json').read_text())['source_sha256']
    g=json.loads((gp/'环境与循环逐次复跑-12-07.json').read_text())['source_sha256']
    n=json.loads((np/'阴性逐次复跑-12-07.json').read_text())
    prior = {x['model']:{k:s['source_sha256'] for k,s in x['source'].items()} for x in n}
    prior.update({'qwen3.7-max':{k:q[k] for k in ('old','new')},'glm-5.1':{k:g[k] for k in ('old','new')}})
    return prior


def tables(trials, prior):
    rows=[]
    status=Counter()
    for t in trials:
        assert prior[t['model']]==t['source']
        index=by_stage(t)
        trial_flips=0
        for case in (*OLD_CASES,*NEW_CASES):
            earlier,later=index['old',case],index['new',case]
            a,b=(sum(z['passed'] for z in group) for group in (earlier,later))
            ag,bg=(sum(z['exit_gate'] for z in group) for group in (earlier,later))
            flip=case in OLD_CASES and (a,b)==(3,0)
            trial_flips+=flip
            rows.append(dict(model=t['model'],screen=t['screen'],probe=case,old_full=a,new_full=b,
                             old_exit_only=ag,new_exit_only=bg,stable_regression=flip,
                             exit_only_missed=flip and (ag,bg)==(3,3)))
        status[t['screen'],bool(trial_flips)]+=1
    return rows,status


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('data',type=Path)
    p.add_argument('diagnostics',type=Path)
    p.add_argument('output',type=Path)
    a=p.parse_args()
    results=json.loads(a.data.read_text())
    rows,status=tables(results,source_evidence(a.diagnostics))
    with a.output.open('w',newline='') as f:
        w=csv.DictWriter(f,list(rows[0]),lineterminator='\n')
        w.writeheader()
        w.writerows(rows)
    print('Trials',len(results),'stable regressions',sum(r['stable_regression'] for r in rows),
          'missed by exit only',sum(r['exit_only_missed'] for r in rows))
    print(dict(status))
