"""Check the exported task ledger without access to private logs."""
from pathlib import Path
import csv,collections,re
root=Path(__file__).resolve().parent
rows=list(csv.DictReader((root/'任务核验-12-20.csv').open()))
assert len(rows)==len({r['task'] for r in rows})==2389
for r in rows:
    assert re.fullmatch(r'\d{4}-\d{3}',r['task']) and int(r['task'][:4])==int(r['pr_index'])
    assert re.fullmatch(r'[\w.-]+/[\w.-]+',r['project'])
    assert int(r['head'])>=int(r['matched'])>=int(r['fail_to_pass'])>=0
    assert int(r['head'])>=int(r['passed'])>=int(r['fail_to_pass'])
    assert (r['status']=='other')==bool(r['blocker'])==(not r['score_sha256'])==(int(r['matched'])==0)
    if r['status']!='other':assert re.fullmatch('[0-9a-f]{64}',r['score_sha256'])
counts=collections.Counter(r['status'] for r in rows)
assert counts==dict(baseline=2241,retry1=81,retry2=1,fixture=7,other=59)
assert sum(int(r['fixture_pairs']) for r in rows)==74
assert sum(int(r['fixture_pairs'])>0 for r in rows)==8
assert sum(r['original_diagnostic']=='unresolved' for r in rows if r['status']=='other')==4
first=[r for r in rows if r['status']=='baseline']
assert len({r['pr_index'] for r in first})==1471
assert sum(int(r['head']) for r in first)==44422
assert sum(int(r['passed']) for r in first)==30406
assert len({r['pr_index'] for r in first if int(r['fail_to_pass'])})==428
print('checks passed',counts)
print('projects',len({r['project'] for r in rows}))
print('remaining',collections.Counter(r['blocker'] for r in rows if r['blocker']))
