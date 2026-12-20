exec(open('fix_scm.py').read().split('for n,h in m')[0].replace('before_scm725','before_font725'))
assert m['host']=='qmx'
a,b=[json.load(open(h+'_fonts.json')) for h in ['4x3090','qmx']]
assert len(a)==16 and a.keys()==b.keys()
for i,r in a.items():
 assert r[:3]==b[i][:3],(i,r,b[i])
 assert r[-2:]==['2.6.1','local']
 src=Path('fonts725')/r[3]
 assert sha(src)==r[3]
 dst=mp.parent/src
 dst.parent.mkdir(exist_ok=True)
 if not dst.exists():shutil.copy2(src,dst)
 assert sha(dst)==r[3]
 m['files'][str(dst.relative_to(root))]=r[3]
for n,h in list(m['files'].items()):
 if not n.endswith('/evaluation/swtbench_runtime_compat.py'):continue
 p=root/n
 assert sha(p)==h
 s=p.read_text()
 marker='    if instance_id == "matplotlib__matplotlib-23964":\n        pack='
 assert s.count(marker)==1
 s=s.replace(marker,'''    # Reuse the same revision and CPython ABI, built with upstream FreeType 2.6.1.
    fonts = FONTMAP725
    if instance_id in fonts:
        commit,path,source,digest,_,_=fonts[instance_id]
        rc,rev=container.exec_run(["git","-C","/testbed","rev-parse","HEAD"])
        if rc or rev.decode().strip()!=commit:
            raise RuntimeError("Font extension checkout mismatch")
        rc,check=container.exec_run(["sha256sum","/testbed/src/ft2font.cpp"])
        if rc or check.decode().split()[0]!=source:
            raise RuntimeError("Font extension source mismatch")
        pack=Path.home()/"Baxxhy/BugReproduce/bench_preflight/fonts725"/digest
        if hashlib.sha256(pack.read_bytes()).hexdigest()!=digest:
            raise RuntimeError("Font extension digest mismatch")
        buf=io.BytesIO()
        with tarfile.open(fileobj=buf,mode="w") as t:
            t.add(pack,arcname=Path(path).name)
        if not container.put_archive(str(Path(path).parent),buf.getvalue()):
            raise RuntimeError("Font extension staging failed")
        rc,out=container.exec_run(["/opt/miniconda3/envs/testbed/bin/python","-c","import matplotlib.ft2font as f;print(f.__file__,f.__freetype_version__)"])
        if rc or out.decode().strip().splitlines()[-1]!=path+" 2.6.1":
            raise RuntimeError("FreeType verification failed "+repr(out[-300:]))
'''.replace("FONTMAP725",repr(a))+marker)
 compile(s,n,'exec')
 write(p,s)
 m['files'][n]=sha(p)
write(mp,json.dumps(m,indent=2,sort_keys=True))
