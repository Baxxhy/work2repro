from pathlib import Path
import csv
p=Path(__file__).resolve().parent.parent
with next(p.glob('20261221-134802-*/逐题字段*.csv')).open(encoding='utf-8-sig') as f:
    rows=list(csv.DictReader(f))
assert len(rows)==len({r['id'] for r in rows})==604
for ds in ('TE','SG','All'):
    data=[r for r in rows if ds in ('All',r['ds'])]
    pending=[r for r in data if r['witness']=='1' and r['match']=='0']
    print(ds,'总题数',len(data),'仓库',len({r['repo'] for r in data}),'筛选有候选',sum(int(r['witness']) for r in data),'有候选未匹配',len(pending),'未匹配涉及仓库',len({r['repo'] for r in pending}),'匹配',sum(int(r['match']) for r in data),'有告警',sum(int(r['alerts']) for r in data))
    if ds=='TE':
        print('待核对任务', ' '.join(r['id'] for r in pending))
