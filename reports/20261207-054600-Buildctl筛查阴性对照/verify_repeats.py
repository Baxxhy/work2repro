"""Check repeated executions only relax the explicitly unordered diamond siblings."""
import argparse
from collections import Counter
import json
from pathlib import Path

LEGAL_LOGS = {('base','left','right','top'), ('base','right','left','top')}


def across_stages(trials):
    count = changed = 0
    for trial in trials:
        lookup = {(row['build'],row['case'],row['repeat']):row for row in trial['cases']}
        for case in ('diamond','diamond_no_cache'):
            for i in range(1,7):
                a,b = (lookup[(stage,case,i)] for stage in ('old','new'))
                logs = [tuple(r['log'] if case=='diamond_no_cache' else r['files']['log.txt']) for r in (a,b)]
                assert a['passed'] and b['passed'] and all(log in LEGAL_LOGS for log in logs)
                count += 1
                changed += logs[0] != logs[1]
    return dict(pairs=count,literal_log_differences=changed)


def run(first, second):
    stage_comparisons = [across_stages(batch) for batch in (first, second)]
    differences=Counter()
    count=0
    assert len(first)==len(second)==3
    for a,b in zip(first,second,strict=True):
        assert {k:v for k,v in a.items() if k!='cases'} == {k:v for k,v in b.items() if k!='cases'}
        for x,y in zip(a['cases'],b['cases'],strict=True):
            count+=1
            if x==y:
                continue
            assert x['case'] in ('diamond','diamond_no_cache'), (a['model'], x, y)
            if x['case']=='diamond':
                earlier,later=tuple(x['files']['log.txt']),tuple(y['files']['log.txt'])
                assert {earlier,later} == LEGAL_LOGS
                x,y=({**z,'files':{**z['files'],'log.txt':[]}} for z in (x,y))
            else:
                assert {tuple(x['log']),tuple(y['log'])} == LEGAL_LOGS
                x,y=({**z,'log':[]} for z in (x,y))
            assert x==y,(a['model'], x,y)
            differences[(a['model'],x['build'],x['case'])]+=1
    return dict(runs=count,exact=count-sum(differences.values()),
                only_sibling_order_changed=sum(differences.values()),
                stage_comparisons=stage_comparisons,
                differences=[dict(model=k[0],stage=k[1],case=k[2],runs=n) for k,n in sorted(differences.items())])


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('first',type=Path)
    p.add_argument('second',type=Path)
    a=p.parse_args()
    print(json.dumps(run(json.loads(a.first.read_text()),json.loads(a.second.read_text())),indent=2))
