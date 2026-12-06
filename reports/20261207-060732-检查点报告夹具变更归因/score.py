"""Summarize code-by-fixture outcomes and verify the independent report observations."""
import argparse
import csv
from collections import defaultdict
import json
from pathlib import Path

FIELDS=('python_version','seed','deterministic','accuracy')


def results(data):
    by=defaultdict(list)
    for row in data['rows']:
        group=tuple(row['changed'])
        rep=row['report']
        assert rep['checkpoint']['valid'] and rep['lineage']['valid'] and rep['lineage']['depth']==2
        assert (row['exit']==0)==rep['manifest']['valid']==rep['overall_reproducible']==(not group)
        by[row['stage'],group].append(row)
    rows=[]
    for (stage,group),runs in by.items():
        assert len(runs)==3
        rows.append(dict(stage=stage,changed_fields=' + '.join(group) or 'none',
                         runs=len(runs),passed=sum(x['exit']==0 for x in runs),
                         valid_manifest=sum(x['report']['manifest']['valid'] for x in runs),
                         valid_lineage=sum(x['report']['lineage']['valid'] for x in runs)))
    assert len(rows)==32
    assert len(data['additions'])==6
    for x in data['additions']:
        rep=x['report']
        assert rep['histogram_enabled']
        if x['test']=='mismatch':
            assert x['exit']==1 and not rep['match']
            target=next(t for t in rep['tensor_results'] if t['name']=='layer1.weight')
            assert target['shape_mismatch'] and 'diff_histogram' not in target
        else:
            assert x['exit']==0 and rep['match']
            assert [i['diff_histogram']['exact'] for i in rep['tensor_results']]==[12,6]
    return rows


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('data',type=Path)
    p.add_argument('table',type=Path)
    a=p.parse_args()
    rows=results(json.loads(a.data.read_text()))
    with a.table.open('w',newline='') as f:
        wr=csv.DictWriter(f,list(rows[0]),lineterminator='\n')
        wr.writeheader()
        wr.writerows(rows)
