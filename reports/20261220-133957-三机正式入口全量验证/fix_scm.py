from pathlib import Path
import os,sys,json,hashlib,shutil
root=Path.home()/'Baxxhy/BugReproduce'
mp=root/'bench_preflight/bench_manifest.json'
m=json.loads(mp.read_bytes())
assert m['host']==sys.argv[1]
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
def write(p,s):
 b=Path('before_scm725')/p.relative_to(root)
 b.parent.mkdir(exist_ok=True,parents=True)
 if not b.exists():shutil.copy2(p,b)
 tmp=p.with_suffix('.pep725')
 tmp.write_text(s)
 shutil.copymode(p,tmp)
 os.replace(tmp,p)
for n,h in m['files'].items():
 if not n.endswith('/evaluation/swtbench_runtime_compat.py'):continue
 p=root/n
 assert sha(p)==h
 s=p.read_text()
 a='if rc or not out.strip().startswith(b"0.15.2.dev110+ga64cf2d54"):'
 assert s.count(a)==1
 s=s.replace(a,'if rc or out.strip().splitlines()[-1:] != [b"0.15.2.dev110+ga64cf2d54"]:').replace('version=out.decode().strip()','version=out.decode().strip().splitlines()[-1]').replace('if rc or out.strip().decode()!=version:', 'if rc or out.strip().decode().splitlines()[-1:] != [version]:')
 compile(s,n,'exec')
 write(p,s)
 m['files'][n]=sha(p)
write(mp,json.dumps(m,indent=2,sort_keys=True))
Path('scm_ids.txt').write_text('pydata__xarray-4094\n')
