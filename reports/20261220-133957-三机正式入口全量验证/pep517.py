from pathlib import Path
import os,sys,json,hashlib,shutil
root=Path.home()/'Baxxhy/BugReproduce'
mp=root/'bench_preflight/bench_manifest.json'
m=json.loads(mp.read_bytes())
assert m['host']==sys.argv[1]
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
def write(p,s):
 b=Path('before_pep517')/p.relative_to(root)
 b.parent.mkdir(exist_ok=True,parents=True)
 if not b.exists():shutil.copy2(p,b)
 tmp=p.with_suffix('.pep725')
 tmp.write_text(s)
 shutil.copymode(p,tmp)
 os.replace(tmp,p)
for n,h in m['files'].items():
 if not n.endswith('tddbench/harness/test_spec.py'):continue
 p=root/n
 assert sha(p)==h
 s=p.read_text()
 a='                install = "python -m pip install --no-index --no-build-isolation -e ."'
 assert s.count(a)==1
 if '# Force the editable' not in s:
  s=s.replace(a,a+'''
                if instance["repo"] == "sympy/sympy":
                    # Force the editable backend directly to avoid nested, isolated setup.py develop.
                    install = "python -m pip install --no-index --use-pep517 --no-build-isolation -e ."''')
  compile(s,n,'exec')
  write(p,s)
  m['files'][n]=sha(p)
write(mp,json.dumps(m,indent=2,sort_keys=True))
print(sha(mp))
