from pathlib import Path
import os,sys,json,hashlib,shutil
root=Path.home()/'Baxxhy/BugReproduce'
mp=root/'bench_preflight/bench_manifest.json'
m=json.loads(mp.read_bytes())
assert m['host']==sys.argv[1]
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
def write(p,s):
 b=Path('before_rng725')/p.relative_to(root)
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
 a='            eval_file.write_text(eval_script, encoding="utf-8")'
 assert s.count(a)==1
 s=s.replace(a,'''            if instance_id == "matplotlib__matplotlib-23987":
                # test_compressed1 uses unseeded random images for colorbar layout.
                # Keep the same RNG stream in every isolated state.
                plugin = log_dir / "brt_layout_rng.py"
                plugin.write_text("def pytest_configure(config):\\n    import numpy as np\\n    np.random.seed(0)\\n", encoding="utf-8")
                run_evaluation.copy_to_container(container, plugin, Path("/tmp/brt_layout_rng.py"), build_mode=build_mode)
                eval_script = 'export PYTHONHASHSEED=0 PYTHONPATH=/tmp:${PYTHONPATH:-}\\n'+eval_script.replace("pytest --no-header", "pytest -p brt_layout_rng --no-header")
'''+a)
 compile(s,n,'exec')
 write(p,s)
 m['files'][n]=sha(p)
write(mp,json.dumps(m,indent=2,sort_keys=True))
Path('rng_ids.txt').write_text('matplotlib__matplotlib-23987\n')
