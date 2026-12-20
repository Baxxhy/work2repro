from pathlib import Path
import os,sys,json,hashlib,shutil
root=Path.home()/'Baxxhy/BugReproduce'
mp=root/'bench_preflight/bench_manifest.json'
m=json.loads(mp.read_bytes())
assert m['host']==sys.argv[1]
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
def write(p,s):
 b=Path('before_source725')/p.relative_to(root)
 b.parent.mkdir(exist_ok=True,parents=True)
 if not b.exists():shutil.copy2(p,b)
 tmp=p.with_suffix('.pep725')
 tmp.write_text(s)
 shutil.copymode(p,tmp)
 os.replace(tmp,p)
helper="""
    def verified_source_install(original):
        # Only reuse an editable package when resolution OUTSIDE cwd points to testbed.
        import shlex
        module = instance['repo'].strip().split('/')[-1]
        if module not in ('sphinx','matplotlib','xarray','pytest','astropy','pylint','seaborn','flask') or 'pip install -e' not in original:
            return original
        probe = ("import os,importlib.util,sys; s=importlib.util.find_spec(" + repr(module) +
                 "); p=s and s.origin and os.path.realpath(s.origin); print('BRT_IMPORT_ORIGIN',p); "
                 "sys.exit(0 if p and p.startswith('/testbed/') and os.path.isfile(p) else 1)")
        return "(cd / && python -c " + shlex.quote(probe) + ") || (" + original.replace("pip install", "pip install --no-index --no-build-isolation") + ") || exit 81"
"""
for n,h in m['files'].items():
 if not n.endswith('tddbench/harness/test_spec.py'):continue
 p=root/n
 assert sha(p)==h
 s=p.read_text()
 a='    if instance["repo"].strip()=="sphinx-doc/sphinx":'
 assert s.count(a)==1
 s=s.replace(a,helper+a).replace('eval_commands.append(specs["install"])','eval_commands.append(verified_source_install(specs["install"]))').replace('eval_commands.append(install)','eval_commands.append(verified_source_install(install))')
 compile(s,n,'exec')
 write(p,s)
 m['files'][n]=sha(p)
write(mp,json.dumps(m,indent=2,sort_keys=True))
print(sha(mp))
