import sys,os,json,hashlib,shutil
from pathlib import Path
root=Path.home()/'Baxxhy/BugReproduce'
mp=root/'bench_preflight/bench_manifest.json'
m=json.loads(mp.read_bytes())
assert m['host']==sys.argv[1]
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
def write(p,s):
 b=Path('before_selector')/p.relative_to(root)
 if p.exists() and not b.exists():
  b.parent.mkdir(parents=True,exist_ok=True)
  shutil.copy2(p,b)
 t=p.with_suffix('.sel725')
 t.write_text(s)
 if p.exists():shutil.copymode(p,t)
 os.replace(t,p)
for n,h in m['files'].items():assert sha(root/n)==h,n
changes={}
for n in m['files']:
 if not n.endswith('tddbench/harness/run_evaluation.py'):continue
 p=root/n
 s=p.read_text()
 if 'import changed_owners' in s:continue
 a='                if item in class_func:'
 assert s.count(a)==1
 s=s.replace('            class_func=get_class_functions(test_output)','''            from tddbench.harness.select_changed import changed_owners
            touched = changed_owners(test_output, test_patch, test_file)
            class_func=get_class_functions(test_output)''').replace(a,'''                if item in touched:
                    for owner in touched[item]:
                        fun2test.append(test_file+"::"+owner+"::"+item)
                elif item in class_func:''')
 assert 'touched = changed_owners' in s
 changes[p]=s
 changes[p.with_name('select_changed.py')]=Path('select_changed.py').read_text()
for p,s in changes.items():compile(s,str(p),'exec')
for p,s in changes.items():
 write(p,s)
 m['files'][str(p.relative_to(root))]=sha(p)
if changes:write(mp,json.dumps(m,sort_keys=True,indent=2))
print('updated',len(changes),sha(mp))
