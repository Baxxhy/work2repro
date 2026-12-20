from pathlib import Path
import os,sys,json,hashlib,shutil
root=Path.home()/'Baxxhy/BugReproduce'
mp=root/'bench_preflight/bench_manifest.json'
m=json.loads(mp.read_bytes())
assert m['host']==sys.argv[1]
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
def write(p,s):
 b=Path('before_trace725')/p.relative_to(root)
 b.parent.mkdir(exist_ok=True,parents=True)
 if not b.exists():shutil.copy2(p,b)
 tmp=p.with_suffix('.pep725')
 tmp.write_text(s)
 shutil.copymode(p,tmp)
 os.replace(tmp,p)
helper=Path('trace_helper.txt').read_text()
changes={}
for n,h in m['files'].items():
 if not n.endswith('/evaluation/swtbench_runtime_compat.py'):continue
 p=root/n
 assert sha(p)==h
 s=p.read_text()
 if 'def _prepare_coverage_tracer' in s:
  s=s[:s.index('def _prepare_coverage_tracer')]+s[s.index('def _evaluation_isolation'):]
 else:
  a='Path(run_evaluation.__file__).parent / "auxillary_src" / "trace.py"\n                )'
  assert s.count(a)==1,n
  s=s.replace(a,a+'\n                trace_file = _prepare_coverage_tracer(trace_file, log_dir / "trace_runtime.py")')
 a='            eval_script = _sphinx_pytest_summary(instance_id, eval_script)'
 assert s.count(a)==1,n
 s=s.replace(a,a+'''
            if instance_id.startswith("astropy__astropy-"):
                eval_script = eval_script.replace("pytest -rA ", "pytest -vv --color=no -rA ")
            if instance_id == "sphinx-doc__sphinx-11445":
                eval_script = eval_script.replace("tox -epy39 -v -- ", "pytest ")
''')+'\n'+helper
 compile(s,n,'exec')
 changes[p]=s
 print(n)
assert changes
for p,s in changes.items():
 write(p,s)
 m['files'][str(p.relative_to(root))]=sha(p)
write(mp,json.dumps(m,indent=2,sort_keys=True))
ids=[i for i in m['cases']['swt'] if i.startswith('pylint-dev__') or i.endswith(('-6938','-7746','-11445','-23987'))]
Path('trace_ids.txt').write_text('\n'.join(ids)+'\n')
print(len(ids))
