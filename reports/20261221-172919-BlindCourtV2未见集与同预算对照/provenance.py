"""Coverage audit based only on historical identifiers."""
from ioenv import *
import csv
dev=read(D/'excluded_dev_tasks.json')
q=read(next(D.parent.glob('20261221-014145*/queue.json')))
sg_ids={r['id'] for r in csv.DictReader(next(D.parent.glob('20261220-154728*/SG任务*.csv')).open())}
assert sg_ids=={k for k in db if sg(k)}
assert {k for k in db if not sg(k)}=={k for k in q if not sg(k)}
assert set(dev['prior_batch'])==set(db)
details={}
for pattern in ['20261221-142802*/plan.json','20261221-160944*/正式对照抽样*.json','20261221-153547*/六题复测*.csv','20261221-155127*/十题与补验*.csv']:
    f=next(D.parent.glob(pattern))
    if f.name=='plan.json':ids=set(read(f)['smoke']+read(f)['contest'])
    else:
        t=f.read_text()
        ids=set(read(f)) if f.suffix=='.json' else {k for row in csv.reader(t.splitlines()) for k in row if k in db}
    assert ids and ids<=dev['directed'].keys(),ids-dev['directed'].keys()
    details[str(f.relative_to(D.parent))]=sorted(ids)
save(D/'历史清单核验-12-21.json',dict(sg=len(sg_ids),te=len(q.keys()-sg_ids),checked=details))
