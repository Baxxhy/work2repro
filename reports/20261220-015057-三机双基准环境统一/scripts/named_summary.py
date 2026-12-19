from pathlib import Path
import os,sys,shutil,hashlib,json
base=Path.home()/'Baxxhy/BugReproduce'
dst=base/'bench_preflight/bench_manifest.json'
manifest=json.loads(dst.read_text())
host=manifest['host']
assert host==sys.argv[1]
def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def check_current():
 for rel,old in manifest['files'].items():
  if digest(base/rel)!=old:raise RuntimeError(f'Unrelated drift: {rel}')
check_current()
new={}
for rel,old in manifest['files'].items():
 p=base/rel
 if p.name!='swtbench_runtime_compat.py':continue
 s=p.read_text()
 if 'def _sphinx_pytest_summary(' not in s:
  marker='            eval_file = log_dir / "eval.sh"'
  assert s.count(marker)==1
  s=s.replace(marker,'            eval_script = _sphinx_pytest_summary(instance_id, eval_script)\n'+marker)
  s=s.replace('test commands, patches,','test selection, patches,').replace('It only makes host-side source transport and cleanup reliable.', 'It also enables named pytest summaries for Sphinx tox runs.')
  s+="""

def _sphinx_pytest_summary(instance_id, script):
    # The official parser requires named PASSED lines. Dots lose test identity.
    if not instance_id.startswith("sphinx-doc__sphinx-"):
        return script
    return re.sub(r"(?m)^((?:python[0-9.]* .+ -m )?tox [^\\n]*? -- )(?=tests/)", r"\\g<1>-rA --color=no ", script)
"""
  ns={'re':__import__('re')}
  exec(s[s.index('def _sphinx_pytest_summary('):],ns)
  f=ns['_sphinx_pytest_summary']
  t='python3 /root/trace.py --count -m tox -epy39 -v -- tests/foo.py'
  assert f('sphinx-doc__sphinx-8721',t)==t.replace('tests/', '-rA --color=no tests/')
  assert f('another',t)==t
 compile(s,str(p),'exec')
 if s!=p.read_text():new[rel]=s
print(host,len(new),'changed',flush=True)
if '--apply' not in sys.argv:sys.exit(0)
backup=Path('summary3_originals')
def put(p,s):
 b=backup/p.relative_to(base)
 b.parent.mkdir(parents=True,exist_ok=True)
 if not b.exists():shutil.copy2(p,b)
 tmp=p.with_suffix('.summary3stage')
 tmp.write_text(s);shutil.copymode(p,tmp);os.replace(tmp,p)
check_current()
for rel,s in sorted(new.items(),key=lambda r:not r[0].endswith('bench_guard.py')):
 put(base/rel,s)
 manifest['files'][rel]=digest(base/rel)
check_current()
if new:put(dst,json.dumps(manifest,sort_keys=True,indent=2))
