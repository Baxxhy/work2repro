import hashlib,json,re
from pathlib import Path
digest=lambda p: hashlib.sha256(p.read_bytes()).hexdigest()
import sys
t,=Path('tdd_final_samples').rglob('report.json')
data=json.loads(t.read_text())['pylint-dev__pylint-4661']
result={'tdd':{k:data[k] for k in ('resolved','total_changed','total_missed','test_before_patch','test_after_patch')}}
result['tdd']['report_sha256']=digest(t)
for kind,run in [('named_output',Path('final_swt.log').read_text().splitlines()[0].split()[-1])]:
 d=Path('swt_final_samples')/run
 p=d/'result.json'
 r=json.loads(p.read_text())['sphinx-doc__sphinx-8721']
 states={}
 for f in d.rglob('test_output.txt'):
  key=next(k for k in f.parts if k in ('pred_pre__audit','pred_post__audit','gold_pre','gold_post','base_pre','base_post'))
  s=re.sub(r'\x1b\[[0-9;]*m','',f.read_text())
  states[key]=dict(passed=int(re.findall(r'(\d+) passed',s)[-1]),failed=int((re.findall(r'(\d+) failed',s) or [0])[-1]),sha256=digest(f),dependencies=json.loads(f.with_name('runtime_dependency_repair.json').read_text())['status'])
 result[kind]=dict(resolved=r['resolved'],tests_pred=r['tests_pred'],added_f2p=r['added_f2p'],states=states,report_sha256=digest(p))
print(json.dumps(result,indent=2))
