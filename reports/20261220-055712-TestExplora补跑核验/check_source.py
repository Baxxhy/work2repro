"""Run from the local TestExplora root. Requires pyarrow and the original snapshot."""
from pathlib import Path
from collections import Counter
import csv,json,hashlib
import pyarrow.parquet as pq
root=Path(__file__).resolve().parent
cols=['instance_id','documentation','test_invokes']
raw=pq.read_table('dev.parquet',columns=cols).to_pylist()
rows=json.load(open('data.json'))
assert len(raw)==len(rows)==1552
assert all(all(a[k]==b[k] for k in cols) for a,b in zip(raw,rows))
empty={i for i,r in enumerate(raw) if not json.loads(r['documentation'])}
keys={f'{i:04}-{j:03}' for i in empty for j,v in enumerate(json.loads(raw[i]['test_invokes']).values()) if v}
with (root/'任务核验-12-20.csv').open() as f:
    ledger={r['task']:r for r in csv.DictReader(f)}
by_status=Counter(ledger[k]['status'] for k in keys)
assert (len(empty),len(keys))==(29,49) and '1425-004' in keys
assert by_status['baseline']==36 and by_status['retry1']+by_status['retry2']==8 and by_status['other']==5
paths=[Path(f)/'1425-004' for f in ('out','fix4/resampled','fix4/resampled2','fix4/resampled3')]
digests={hashlib.sha256((p/'prompt.txt').read_bytes()).hexdigest() for p in paths}
assert len(digests)==1 and all(json.loads((p/'outcome.json').read_text())['result']=='no_executable_test' for p in paths[1:])
print('PR rows matched on three fields',len(raw))
print('empty docs',len(empty),'PRs',len(keys),'tasks',sorted(by_status.items()))
print('1425-004 identical prompt SHA256',digests.pop())
