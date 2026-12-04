"""Retrospective scoring of the selected probes on hidden mutants."""
import ast,csv
from pathlib import Path
root=Path(__file__).resolve().parent
exec((root/'replay.py').read_text().split('# Witness for each error')[0])
with (root/'查询结果-12-04.csv').open() as f, (root/'探测区分能力-12-04.csv').open('w') as out:
    w=csv.writer(out,lineterminator='\n')
    w.writerow(['suite','case','counting','range','strict'])
    for r in csv.DictReader(f):
        n,*variants=evaluate((int(r['suite'])-1)%3,ast.literal_eval(r['quantities']))
        assert str(n)==r['qualifies']
        w.writerow([r['suite'],r['case'],*[int(v!=n) for v in variants]])
