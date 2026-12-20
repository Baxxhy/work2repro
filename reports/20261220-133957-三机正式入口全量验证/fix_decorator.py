from pathlib import Path
import os,sys,json,hashlib,shutil
root=Path.home()/'Baxxhy/BugReproduce'
mp=root/'bench_preflight/bench_manifest.json'
m=json.loads(mp.read_bytes())
assert m['host']==sys.argv[1]
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
def write(p,s):
 b=Path('before_decorator725')/p.relative_to(root)
 b.parent.mkdir(exist_ok=True,parents=True)
 if not b.exists():shutil.copy2(p,b)
 tmp=p.with_suffix('.pep725')
 tmp.write_text(s)
 shutil.copymode(p,tmp)
 os.replace(tmp,p)
for n,h in m['files'].items():
 if not n.endswith('tddbench/harness/run_evaluation.py'):continue
 p=root/n
 assert sha(p)==h
 s=p.read_text()
 a='            for item in contributing_functions[test_file]:'
 assert s.count(a)==1
 s=s.replace(a,'''            # Git hunk headings can refer to the *preceding* method when
            # the edited line is in a parametrization decorator. For a
            # duplicate name, use the method owning that decorator.
            targets = contributing_functions[test_file]
            if len(targets) == 1 and len(touched) == 1 and next(iter(targets)) not in touched:
                import ast as _ast
                nodes = [f for cls in _ast.parse(test_output).body if isinstance(cls, _ast.ClassDef)
                         for f in cls.body if isinstance(f, (_ast.FunctionDef, _ast.AsyncFunctionDef))]
                prior = next(iter(targets))
                current = next(iter(touched))
                if (sum(f.name == prior for f in nodes) > 1 and current.startswith("test_")
                        and any(f.name == current and f.decorator_list for f in nodes)):
                    targets = [current]
            for item in targets:''')
 compile(s,n,'exec')
 write(p,s)
 m['files'][n]=sha(p)
write(mp,json.dumps(m,indent=2,sort_keys=True))
print(sha(mp))
