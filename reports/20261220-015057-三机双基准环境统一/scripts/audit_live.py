import csv,sys,json,gzip,hashlib,re
from pathlib import Path
host,run=sys.argv[1:]
def digest(b):return hashlib.sha256(b).hexdigest()
key='tdd_sphinx-doc__sphinx-7985'
root=Path.home()/'Baxxhy/BugReproduce/bench_preflight/live7985'
d=root/'runs'/run
summary=json.loads((d/'result.json').read_text())
assert summary['host']==host and summary['status']=='target_transition'
first=json.loads((Path('live_net01')/(key+'.json')).read_text())
assert first['image']==summary['image'] and first['command']==summary['command'] and 'cleanup' not in first
assert all(first[n][0]==0 for n in ['base','apply_test','apply_fix'])
summary['initial_live']={}
for stage in ('before','after'):
 b=gzip.open(d/(key+'.'+stage+'.gz'),'rb').read()
 assert digest(b)==summary[stage]['sha256']
 orig=gzip.open(Path('live_net01')/(key+'.'+stage+'.gz'),'rb').read()
 tests={name:flag for flag,name in re.findall(r'(?m)^(FAILED|PASSED) tests/test_build_linkcheck\.py::(\w+)',orig.decode(errors='replace'))}
 assert tests==summary[stage]['tests'] and first[stage][0]==summary[stage]['exit']
 summary['initial_live'][stage]=dict(sha256=digest(orig),tests=tests,exit=first[stage][0])
offline=gzip.open(Path('normalized')/(key+'.after.gz'),'rb').read()
summary['offline_after_sha256']=digest(offline)
summary['unresolved_reference_warning']=b'Unknown target name: "http://www.sphinx-doc.org/en/1.4.8/tutorial.html' in offline
summary['deployed']={p.name:digest(p.read_bytes()) for p in root.iterdir() if p.suffix in ('.py','.sh')}
print(json.dumps(summary,indent=2,sort_keys=True))
