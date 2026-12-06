"""Aggregate invariant-bound native observations for the archive report."""
import argparse
import csv
import json
from pathlib import Path
from collections import defaultdict


def groups(result):
    rows=defaultdict(list)
    for entry in result['cases']:
        rows[entry['build'],entry['case']].append(entry)
    for (build,fixture), items in rows.items():
        assert len(items)==6
        yield dict(build=build,fixture=fixture,runs=len(items),passes=sum(x['passed'] for x in items),
                   cycle_rejected=sum(x.get('detected',False) for x in items),
                   changed_cache_input_observed=sum(x.get('changed_inputs_observed',False) for x in items),
                   repeat_cached=sum(x.get('hit',False) for x in items))


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('data',type=Path)
    p.add_argument('table',type=Path)
    a=p.parse_args()
    rows=list(groups(json.loads(a.data.read_text())))
    with a.table.open('w',newline='') as f:
        w=csv.DictWriter(f,list(rows[0]),lineterminator='\n')
        w.writeheader()
        w.writerows(rows)
