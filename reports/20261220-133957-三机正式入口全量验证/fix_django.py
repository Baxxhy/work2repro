from pathlib import Path
import os,json,shutil,hashlib,sys
root=Path.home()/'Baxxhy/BugReproduce'
mp=root/'bench_preflight/bench_manifest.json'
doc=json.loads(mp.read_text())
assert doc['host']==sys.argv[1]
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
def write(p,s):
 b=Path('before_django')/p.relative_to(root)
 b.parent.mkdir(exist_ok=True,parents=True)
 if not b.exists():shutil.copy2(p,b)
 t=p.with_suffix('.stage_dj')
 t.write_text(s)
 shutil.copymode(p,t)
 os.replace(t,p)
changes={}
for n,old in doc['files'].items():
 p=root/n
 if not n.endswith('tddbench/harness/test_spec.py'):continue
 assert sha(p)==old
 s=p.read_text()
 if '# Offline Django editable install' in s:continue
 a='            eval_commands.append(specs["install"])'
 assert s.count(a)==2
 idx=s.rindex(a)
 s=s[:idx]+'''            # Offline Django editable install uses the image's existing build tools.
            install = specs["install"]
            if instance["repo"] == "django/django" and install == "python -m pip install -e .":
                install = "python -m pip install --no-index --no-build-isolation -e ."
            eval_commands.append(install)'''+s[idx+len(a):]
 compile(s,n,'exec')
 changes[p]=s
for p,s in changes.items():
 write(p,s)
 doc['files'][str(p.relative_to(root))]=sha(p)
if changes:write(mp,json.dumps(doc,sort_keys=True,indent=2))
print(len(changes),sha(mp))
