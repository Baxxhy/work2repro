import csv
from pathlib import Path
rows=list(csv.DictReader((Path(__file__).parent/'原生回放-12-04.csv').open()))
assert len(rows)==36
for i in range(1,10):
    cases=[r for r in rows if int(r['suite'])==i]
    valid=all(r['expected']==r['native'] and r['unique_suite']=='True' for r in cases)
    hits=[any(r['native']!=r[key] for r in cases) for key in ('counting_error','range_error','strict_error')]
    print(i,cases[0]['rule'],sum(r['expected']==r['native'] for r in cases),valid,hits)
