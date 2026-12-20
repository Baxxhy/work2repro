exec(open('fix_scm.py').read().split('for n,h in m')[0].replace('before_scm725','before_dvipng725'))
assert m['host']!='local'
src=Path('dvipng725.tar.gz')
digest=Path('dvipng725.sha').read_text().strip()
assert sha(src)==digest
dst=mp.parent/src.name
if not dst.exists():shutil.copyfile(src,dst)
assert sha(dst)==digest
m['files'][str(dst.relative_to(root))]=digest
for n,h in list(m['files'].items()):
 if not n.endswith('/evaluation/swtbench_runtime_compat.py'):continue
 p=root/n
 assert sha(p)==h
 s=p.read_text()
 a='        rc,out=container.exec_run(["/bin/bash","-c","export LD_LIBRARY_PATH=/opt/tex725/lib; latex'
 assert s.count(a)==1
 s=s.replace(a,'''        extra=pack.with_name("dvipng725.tar.gz")
        if hashlib.sha256(extra.read_bytes()).hexdigest()!="DIGEST725":
            raise RuntimeError("Dvipng package digest mismatch")
        with extra.open("rb") as bundle:
            if not container.put_archive("/",bundle):
                raise RuntimeError("Dvipng installation failed")
'''.replace('DIGEST725',digest)+a.replace('; latex','; tex --version && dvipng --version && latex')).replace('return ["tex725.tar.gz"]','return ["tex725.tar.gz","dvipng725.tar.gz"]')
 compile(s,n,'exec')
 write(p,s)
 m['files'][n]=sha(p)
write(mp,json.dumps(m,indent=2,sort_keys=True))
