from pathlib import Path
from collections import Counter
import csv
path = next(Path(__file__).resolve().parent.parent.glob('20261221-092516-*/逐题效果-*.csv'))
with path.open(encoding='utf-8-sig') as f:
    rows = [x for x in csv.DictReader(f) if x['strict'] in ('0','1')]
for ds in ('SG','TE'):
    r=[x for x in rows if x['ds']==ds]
    print(ds, len(r), '题',len({x['repo'] for x in r}),'仓库')
    for key in ('refine','certified','matched','alerts'):
        print(key,dict(Counter(x[key] for x in r)))
