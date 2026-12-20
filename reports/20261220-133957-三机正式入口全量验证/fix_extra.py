from pathlib import Path
import os,sys,json,hashlib,shutil
root=Path.home()/'Baxxhy/BugReproduce'
mp=root/'bench_preflight/bench_manifest.json'
m=json.loads(mp.read_bytes())
assert m['host']==sys.argv[1]
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
def write(p,s):
 b=Path('before_extra725')/p.relative_to(root)
 b.parent.mkdir(exist_ok=True,parents=True)
 if not b.exists():shutil.copy2(p,b)
 tmp=p.with_suffix('.pep725')
 tmp.write_text(s)
 shutil.copymode(p,tmp)
 os.replace(tmp,p)
lock=json.loads(Path('extra_lock.json').read_bytes())
extra='''
    extra = {
        "pytest-dev__pytest-8399": [("nose","nose")],
        "pylint-dev__pylint-8898": [("setuptools","_distutils_hack")],
        "pytest-dev__pytest-5413": [("decorator","decorator")],
        "pytest-dev__pytest-5692": [("execnet","execnet"),("pytest-forked","pytest_forked"),("pytest-xdist","xdist")],
    }
    if instance_id in extra:
        import hashlib
        lock = LOCK725
        python = "/opt/miniconda3/envs/testbed/bin/python"
        changes = []
        for name,mod in extra[instance_id]:
            probe=[python,"-c","import "+mod]
            if not container.exec_run(probe).exit_code:
                continue
            filename,digest=lock[name]
            path=ROMAN_WHEEL.parent/filename
            if hashlib.sha256(path.read_bytes()).hexdigest()!=digest:
                raise RuntimeError("Wheel checksum mismatch "+filename)
            buf=io.BytesIO()
            with tarfile.open(fileobj=buf,mode="w") as t:
                t.add(path,arcname=filename)
            if not container.put_archive("/tmp",buf.getvalue()):
                raise RuntimeError("Wheel staging failed "+filename)
            rc,out=container.exec_run([python,"-m","pip","install","--no-index","--no-deps","--force-reinstall","/tmp/"+filename])
            if rc or container.exec_run(probe).exit_code:
                raise RuntimeError("Offline import failed "+filename+repr(out[-300:]))
            changes.append(filename)
        return {"status":"REPAIRED" if changes else "ALREADY_AVAILABLE","changes":changes}
'''.replace('LOCK725',repr(lock))
for n,h in list(m['files'].items()):
 if not n.endswith('/bench_pinned.py'):continue
 p=root/n
 assert sha(p)==h
 s=p.read_text()
 a='    if instance_id in ("matplotlib__matplotlib-23299"'
 assert s.count(a)==1,n
 s=s.replace(a,extra+a)
 compile(s,n,'exec')
 for filename,digest in lock.values():
  src=Path('extra_wheels')/filename
  assert sha(src)==digest
  dst=p.parent/'wheels'/filename
  dst.parent.mkdir(exist_ok=True)
  if not dst.exists():shutil.copyfile(src,dst)
  assert sha(dst)==digest
  m['files'][str(dst.relative_to(root))]=digest
 write(p,s)
 m['files'][n]=sha(p)
 print(n)
write(mp,json.dumps(m,indent=2,sort_keys=True))
Path('extra_tdd.txt').write_text('pytest-dev__pytest-8399\npylint-dev__pylint-8898\n')
Path('extra_swt.txt').write_text('pytest-dev__pytest-5413\npytest-dev__pytest-5692\n')
