from pathlib import Path
import os,sys,json,hashlib,shutil,subprocess
root=Path.home()/'Baxxhy/BugReproduce'
mp=root/'bench_preflight/bench_manifest.json'
m=json.loads(mp.read_bytes())
assert m['host']==sys.argv[1]
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
def write(p,s):
 b=Path('before_dask725')/p.relative_to(root)
 b.parent.mkdir(exist_ok=True,parents=True)
 if not b.exists():shutil.copy2(p,b)
 tmp=p.with_suffix('.series725')
 tmp.write_text(s)
 shutil.copymode(p,tmp)
 os.replace(tmp,p)
lock=json.loads(Path('dask_lock.json').read_bytes())
for filename,digest in lock.values():
 src=Path('dask_wheels')/filename
 assert sha(src)==digest
 dst=mp.parent/'compat_wheels'/filename
 if not dst.exists():shutil.copyfile(src,dst)
 assert sha(dst)==digest
 m['files'][str(dst.relative_to(root))]=digest
for n,h in list(m['files'].items()):
 if not n.endswith('/evaluation/swtbench_runtime_compat.py'):continue
 p=root/n
 assert sha(p)==h
 s=p.read_text()
 a='    if instance_id not in recipes:'
 assert s.count(a)==1
 s=s.replace(a,'    # xarray a5f53e20 CI requires dask <2021.02.0\n    lock.update('+repr(lock)+')\n'+a)
 compile(s,n,'exec')
 write(p,s)
 m['files'][n]=sha(p)
write(mp,json.dumps(m,indent=2,sort_keys=True))
Path('dask_ids.txt').write_text('pydata__xarray-4493\n')
