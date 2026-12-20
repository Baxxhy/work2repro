from pathlib import Path
import os,sys,json,hashlib,shutil
root=Path.home()/'Baxxhy/BugReproduce'
mp=root/'bench_preflight/bench_manifest.json'
m=json.loads(mp.read_bytes())
assert m['host']==sys.argv[1]
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
def write(p,s):
 b=Path('before_inventory725')/p.relative_to(root)
 b.parent.mkdir(exist_ok=True,parents=True)
 if not b.exists():shutil.copy2(p,b)
 tmp=p.with_suffix('.pep725')
 tmp.write_text(s)
 shutil.copymode(p,tmp)
 os.replace(tmp,p)
for n,h in m['files'].items():
 if not n.endswith('tddbench/harness/run_evaluation.py'):continue
 p=root/n
 assert sha(p)==h
 s=p.read_text()
 a='    containers = client.containers.list(all=True)\n    for container in containers:\n        if run_id in container.name:'
 assert s.count(a)==1
 s=s.replace(a,'''    # Limit summary inventory to this run, tolerate concurrent Docker cleanup.
    import re as _re
    filters = {"name": run_id} if _re.fullmatch(r"[A-Za-z0-9_-]+", run_id) else None
    containers = client.containers.list(all=True, filters=filters, ignore_removed=True)
    for container in containers:
        if run_id in container.name:''')
 compile(s,n,'exec')
 write(p,s)
 print(n)
 m['files'][n]=sha(p)
write(mp,json.dumps(m,indent=2,sort_keys=True))
print(sha(mp))
