import hashlib,json,re
from pathlib import Path
digest=lambda p: hashlib.sha256(p.read_bytes()).hexdigest()
t=next(Path('tdd_guard_samples').rglob('report.json'))
result={'pylint-dev__pylint-4661':dict(json.loads(t.read_text())['pylint-dev__pylint-4661'],report_sha256=digest(t))}
for kind,run in [('original_output','offline_eae888dc1815'),('named_output','offline_58f3884f7c94')]:
 d=Path('swt_guard_samples')/run
 p=d/'result.json'
 r=json.loads(p.read_text())['sphinx-doc__sphinx-8721']
 states={}
 for f in d.rglob('test_output.txt'):
  key=next(k for k in f.parts if k in ('pred_pre__audit','pred_post__audit','gold_pre','gold_post','base_pre','base_post'))
  s=re.sub(r'\x1b\[[0-9;]*m','',f.read_text())
  states[key]=dict(passed=int(re.findall(r'(\d+) passed',s)[-1]),failed=int((re.findall(r'(\d+) failed',s) or [0])[-1]),sha256=digest(f),dependencies=json.loads(f.with_name('runtime_dependency_repair.json').read_text())['status'])
 result[kind]=dict(resolved=r['resolved'],tests_pred=r['tests_pred'],added_f2p=r['added_f2p'],states=states,report_sha256=digest(p))
print(json.dumps(result,indent=2))
