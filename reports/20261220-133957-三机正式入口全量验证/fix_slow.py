from pathlib import Path
import os,sys,json,hashlib,shutil
root=Path.home()/'Baxxhy/BugReproduce'
mp=root/'bench_preflight/bench_manifest.json'
m=json.loads(mp.read_bytes())
assert m['host']==sys.argv[1]
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
def write(p,s):
 b=Path('before_slow725')/p.relative_to(root)
 b.parent.mkdir(exist_ok=True,parents=True)
 if not b.exists():shutil.copy2(p,b)
 tmp=p.with_suffix('.pep725')
 tmp.write_text(s)
 shutil.copymode(p,tmp)
 os.replace(tmp,p)
for n,h in m['files'].items():
 if not n.endswith('/evaluation/swtbench_runtime_compat.py'):continue
 p=root/n
 assert sha(p)==h
 s=p.read_text()
 a='            raw_output = run_evaluation.exec_run_with_timeout('
 assert s.count(a)==1,n
 s=s.replace(a,'''            # Instrumented full-file SymPy runs exceeded the upstream default on two hosts.
            if instance_id == "sympy__sympy-13437" and compute_coverage and timeout == 1800:
                timeout = int(os.environ.get("BRT_SWT_SYMPY_13437_TIMEOUT", "7200"))
                if timeout <= 0:
                    raise ValueError("Invalid timeout for sympy-13437")
                logger.info("Instrumented sympy-13437 timeout: %s seconds", timeout)
'''+a)
 compile(s,n,'exec')
 write(p,s)
 m['files'][n]=sha(p)
write(mp,json.dumps(m,indent=2,sort_keys=True))
print(sha(mp))
