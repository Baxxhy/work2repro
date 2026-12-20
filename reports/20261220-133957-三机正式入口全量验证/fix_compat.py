from pathlib import Path
import os,sys,json,hashlib,shutil
root=Path.home()/'Baxxhy/BugReproduce'
mp=root/'bench_preflight/bench_manifest.json'
m=json.loads(mp.read_bytes())
assert m['host']==sys.argv[1]
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
def write(p,s):
 b=Path('before_compat725')/p.relative_to(root)
 b.parent.mkdir(exist_ok=True,parents=True)
 if not b.exists():shutil.copy2(p,b)
 tmp=p.with_suffix('.pep725')
 tmp.write_text(s)
 shutil.copymode(p,tmp)
 os.replace(tmp,p)
lock=json.loads(Path('compat_lock.json').read_bytes())
recipes={}
for n in (23314,24149,24334,24970,25079,26011):recipes['matplotlib__matplotlib-'+str(n)]=['pandas311']
recipes.update({'mwaskom__seaborn-2848':['pandas39'],'pydata__xarray-4493':['distributed'],'pydata__xarray-4094':['pandas310'],'sphinx-doc__sphinx-8474':['docutils','Pygments'],'scikit-learn__scikit-learn-10949':['atomicwrites','wcwidth','pytest'],'pylint-dev__pylint-7080':['tomlkit'],'pylint-dev__pylint-7114':['tomlkit']})
helper='''
def _offline_swt_versions(container, instance_id):
    import io, tarfile, hashlib
    recipes = RECIPES725
    lock = LOCK725
    if instance_id not in recipes:
        return []
    py = "/opt/miniconda3/envs/testbed/bin/python"
    wheel_dir = Path.home() / "Baxxhy/BugReproduce/bench_preflight/compat_wheels"
    paths = []
    for name in recipes[instance_id]:
        filename, digest = lock[name]
        wheel = wheel_dir / filename
        if hashlib.sha256(wheel.read_bytes()).hexdigest() != digest:
            raise RuntimeError("Unexpected wheel digest " + filename)
        buf=io.BytesIO()
        with tarfile.open(fileobj=buf,mode="w") as t:
            t.add(wheel,arcname=filename)
        if not container.put_archive("/tmp",buf.getvalue()):
            raise RuntimeError("Could not stage "+filename)
        paths.append("/tmp/"+filename)
    rc,out = container.exec_run([py,"-m","pip","install","--no-index","--disable-pip-version-check","--no-deps",*paths])
    if rc:
        raise RuntimeError("Offline install failed: "+repr(out[-500:]))
    for name in recipes[instance_id]:
        mod = "pandas" if name.startswith("pandas") else name.lower()
        rc,out = container.exec_run([py,"-c","import "+mod])
        if rc:
            raise RuntimeError("Import failed "+mod+repr(out[-500:]))
    return [Path(p).name for p in paths]
'''.replace('RECIPES725',repr(recipes)).replace('LOCK725',repr(lock))
for filename,digest in lock.values():
 src=Path('compat_wheels')/filename
 assert sha(src)==digest
 dst=mp.parent/'compat_wheels'/filename
 dst.parent.mkdir(exist_ok=True)
 if not dst.exists():shutil.copyfile(src,dst)
 assert sha(dst)==digest
 m['files'][str(dst.relative_to(root))]=digest
for n,h in list(m['files'].items()):
 if not n.endswith('/evaluation/swtbench_runtime_compat.py'):continue
 p=root/n
 assert sha(p)==h
 s=p.read_text()
 a='            (log_dir / "runtime_dependency_repair.json").write_text('
 assert s.count(a)==1,n
 s=s.replace(a,'''            dependency_audit["compat_wheels"] = _offline_swt_versions(container, instance_id)
            if instance_id == "scikit-learn__scikit-learn-10949":
                eval_script = eval_script.replace("pytest --no-header ", "pytest ")
'''+a)+'\n'+helper
 compile(s,n,'exec')
 write(p,s)
 m['files'][n]=sha(p)
write(mp,json.dumps(m,indent=2,sort_keys=True))
ids=sorted(set(recipes)|{'django__django-14382','django__django-15781','django__django-15851'})
Path('compat_ids.txt').write_text('\n'.join(ids)+'\n')
print(len(ids))
