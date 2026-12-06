"""Measure whether a different local dependency radius changes static evidence."""
import argparse
import csv
import json
from pathlib import Path
import sys
import tempfile

import trace_inputs
import trace_writes

ROOT=Path(__file__).resolve().parent


def collect(path):
    with path.open(newline='') as f:
        rows=list(csv.DictReader(f))
    return dict(total=len(rows), comparable=sum(r['fixture_status'].startswith('matched_') for r in rows),
                changes=sum(r['fixture_status']=='matched_path_changed' for r in rows),
                unique_changes=len({tuple(r[k] for k in ('task','round','origin','requirement','scenario'))
                                    for r in rows if r['fixture_status']=='matched_path_changed'}))


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for name in ('extracted','index','registry'):
        p.add_argument(name,type=Path)
    a=p.parse_args()
    trace_inputs.load=trace_writes.augment
    trace_inputs.trace=trace_writes.extension
    rows=[]
    for window in (80,160,320):
        with tempfile.TemporaryDirectory() as directory:
            trace_inputs.ROOT=Path(directory)
            trace_writes.WINDOW=window
            sys.argv=[sys.argv[0],str(a.extracted),str(a.index),str(a.registry)]
            trace_inputs.main()
            stats=collect(Path(directory)/'断言与静态夹具-12-07.csv')
            rows.append(dict(window=window,**stats))
    with (ROOT/'追踪范围敏感性-12-07.json').open('w') as f:
        json.dump(rows,f,ensure_ascii=False,indent=2)
        f.write('\n')
