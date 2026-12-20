from pathlib import Path
import os,sys,json,hashlib,shutil
root=Path.home()/'Baxxhy/BugReproduce'
mp=root/'bench_preflight/bench_manifest.json'
m=json.loads(mp.read_bytes())
assert m['host']==sys.argv[1]
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
def write(p,s):
 b=Path('before_list725')/p.relative_to(root)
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
 a='    _INSTALLED = True'
 assert s.count(a)==1
 s=s.replace(a,a+'''
    # The summary only reads names. Narrow its inventory to this run and
    # tolerate concurrent deletion between /containers/json and inspect.
    import sys as _sys
    from docker.models.containers import ContainerCollection
    original_list = ContainerCollection.list
    def list_for_summary(self, *args, **kwargs):
        caller = _sys._getframe(1)
        if (caller.f_code.co_filename.endswith("/run_evaluation.py")
                and not args and kwargs == {"all": True}):
            kwargs["ignore_removed"] = True
            rid = caller.f_locals.get("run_id")
            if isinstance(rid, str) and re.fullmatch(r"[A-Za-z0-9_-]+", rid):
                kwargs["filters"] = {"name": rid}
        return original_list(self, *args, **kwargs)
    ContainerCollection.list = list_for_summary
''')
 compile(s,n,'exec')
 write(p,s)
 m['files'][n]=sha(p)
write(mp,json.dumps(m,indent=2,sort_keys=True))
print(sha(mp))
