import csv
from pathlib import Path
rows=list(csv.DictReader((Path(__file__).parent/'逐路径-12-04.csv').open()))
for group in ['open','guided']:
    tests = [r for r in rows if r['group']==group]
    print(group, 'expected_correct',sum(r['expected']==r['git'] for r in tests), 'fixed_agrees_Git',sum(r['after']==r['git'] for r in tests),'n=',len(tests))
    for suite in sorted({r['suite'] for r in tests}):
        cases=[r for r in tests if r['suite']==suite]
        separates=any(r['before']!=r['after'] for r in cases)
        valid=all(r['coexist']=='True' and r['expected']==r['after'] for r in cases)
        old_fails=any(r['expected']!=r['before'] for r in cases)
        print(suite,'separates',separates,'valid',valid,'kill',valid and old_fails)
