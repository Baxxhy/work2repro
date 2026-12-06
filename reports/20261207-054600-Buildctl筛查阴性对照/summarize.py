"""Treat trials as units and keep unresolved recoveries in the denominator."""
import argparse
from collections import defaultdict
import csv
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def summarize(results):
    table = []
    for trial in results:
        info = {k: trial[k] for k in ('model','trial')}
        if 'cases' not in trial:
            table.append(dict(**info, case='', old_n=0, old_pass=0, new_n=0, new_pass=0,
                              regression='unresolved', recovery_error=trial['recovery_error']))
            continue
        combos=defaultdict(list)
        for x in trial['cases']:
            combos[x['case'],x['build']].append(x)
        for name in sorted({k[0] for k in combos}):
            earlier, later = combos[name,'old'],combos[name,'new']
            assert len(earlier) == len(later) == 6
            a,b=(sum(z['passed'] for z in run) for run in (earlier, later))
            if name == 'imports':
                outcome='new_obligation'
            elif a == 6 and b == 0:
                outcome='regression'
            elif a == 6 and b == 6:
                outcome='preserved'
            elif a == 0 and b == 0:
                outcome='already_failing'
            else:
                outcome='mixed_or_improved'
            table.append(dict(**info,case=name,old_n=len(earlier),old_pass=a,new_n=len(later),new_pass=b,
                              regression=outcome,recovery_error=''))
    return table


if __name__ == '__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('observations',type=Path)
    p.add_argument('csv',type=Path)
    a=p.parse_args()
    records=summarize(json.loads(a.observations.read_text()))
    with a.csv.open('w',newline='') as f:
        w=csv.DictWriter(f,list(records[0]),lineterminator='\n')
        w.writeheader()
        w.writerows(records)
