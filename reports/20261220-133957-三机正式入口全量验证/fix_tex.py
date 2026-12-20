exec(open('fix_scm.py').read().split('for n,h in m')[0].replace('before_scm725','before_tex725'))
assert m['host']!='local'
src=Path('tex725.tar.gz')
digest=Path('tex725.sha').read_text().strip()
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
 a='    if instance_id not in recipes:'
 assert s.count(a)==1
 s=s.replace(a,'''    if instance_id == "matplotlib__matplotlib-23964":
        pack=Path.home()/"Baxxhy/BugReproduce/bench_preflight/tex725.tar.gz"
        if hashlib.sha256(pack.read_bytes()).hexdigest()!="DIGEST725":
            raise RuntimeError("TeX package digest mismatch")
        with pack.open("rb") as bundle:
            if not container.put_archive("/",bundle):
                raise RuntimeError("Could not stage TeX tools")
        rc,out=container.exec_run(["/bin/bash","-c","export LD_LIBRARY_PATH=/opt/tex725/lib; latex --version && gs --version && dvips --version"])
        if rc:
            raise RuntimeError("TeX tools failed "+repr(out[-400:]))
        return ["tex725.tar.gz"]
'''.replace('DIGEST725',digest)+a)
 a='            eval_file.write_text(eval_script, encoding="utf-8")'
 assert s.count(a)==1
 s=s.replace(a,'''            if instance_id == "matplotlib__matplotlib-23964":
                eval_script = 'export LD_LIBRARY_PATH=/opt/tex725/lib:${LD_LIBRARY_PATH:-}\\n'+eval_script
'''+a)
 compile(s,n,'exec')
 write(p,s)
 m['files'][n]=sha(p)
write(mp,json.dumps(m,indent=2,sort_keys=True))
Path('tex_ids.txt').write_text('matplotlib__matplotlib-23964\n')
