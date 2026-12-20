from pathlib import Path
import os,sys,json,hashlib,shutil,subprocess
root=Path.home()/'Baxxhy/BugReproduce'
mp=root/'bench_preflight/bench_manifest.json'
m=json.loads(mp.read_bytes())
assert m['host']==sys.argv[1]
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
def write(p,s):
 b=Path('before_series725')/p.relative_to(root)
 b.parent.mkdir(exist_ok=True,parents=True)
 if not b.exists():shutil.copy2(p,b)
 tmp=p.with_suffix('.series725')
 tmp.write_text(s)
 shutil.copymode(p,tmp)
 os.replace(tmp,p)
lock=json.loads(Path('series_lock.json').read_bytes())
for filename,digest in lock.values():
 src=Path('series_wheels')/filename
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
 s=s.replace(a,'    lock.update('+repr(lock)+')\n'+'''    recipes["pydata__xarray-4094"] = ["pandas310", "typing-extensions", "setuptools-scm"]
    recipes["pydata__xarray-4493"] = ["dask", "distributed"]
    recipes["mwaskom__seaborn-2848"] = ["pandas39", "pytest"]
'''+a).replace('else name.lower()', 'else name.lower().replace("-", "_")')
 a='    return [Path(p).name for p in paths]'
 assert s.count(a)==1
 s=s.replace(a,'''    if instance_id == "pydata__xarray-4094":
        # This shallow image has no tags. Supply the real git describe
        # result to setuptools_scm's native parser for this exact checkout.
        import subprocess
        desc = subprocess.check_output(["git","-C", str(Path.home()/"Baxxhy/BugReproduce/swe_repos/xarray"),
                "describe","--tags","--long","--abbrev=9","a64cf2d5476e7bbda099b34c40b7be1880dbd39a"]).decode().strip()
        if desc != "v0.15.1-110-ga64cf2d54":
            raise RuntimeError("Unexpected Xarray SCM history")
        probe = ("from setuptools_scm.version import meta,guess_next_dev_version,get_local_node_and_date; "
                 "tag,distance,node="+repr(desc)+".rsplit('-',2); "
                 "v=meta(tag,distance=int(distance),node=node); "
                 "print(guess_next_dev_version(v)+get_local_node_and_date(v))")
        rc,base=container.exec_run(["git","-C","/testbed","rev-parse","HEAD"])
        if rc or base.strip()!=b"a64cf2d5476e7bbda099b34c40b7be1880dbd39a":
            raise RuntimeError("Unexpected Xarray revision")
        rc,out=container.exec_run([py,"-c",probe])
        if rc or not out.strip().startswith(b"0.15.2.dev110+ga64cf2d54"):
            raise RuntimeError("SCM metadata unavailable "+repr(out[-400:]))
        version=out.decode().strip()
        rc,out=container.exec_run([py,"-m","pip","install","--no-build-isolation","--no-index","--no-deps","-e","/testbed"],
            environment={"SETUPTOOLS_SCM_PRETEND_VERSION_FOR_XARRAY":version})
        if rc:
            raise RuntimeError("SCM install failed "+repr(out[-500:]))
        rc,out=container.exec_run([py,"-c","import xarray;print(xarray.__version__)"])
        if rc or out.strip().decode()!=version:
            raise RuntimeError("SCM version check failed "+repr(out[-400:]))
        paths.append(version)
'''+a)
 compile(s,n,'exec')
 write(p,s)
 m['files'][n]=sha(p)
write(mp,json.dumps(m,indent=2,sort_keys=True))
Path('series_ids.txt').write_text('pydata__xarray-4094\npydata__xarray-4493\nmwaskom__seaborn-2848\npylint-dev__pylint-7080\npylint-dev__pylint-7114\n')
