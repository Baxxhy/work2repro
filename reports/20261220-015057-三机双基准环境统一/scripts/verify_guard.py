import json,sys,hashlib,importlib.util
from pathlib import Path
from types import SimpleNamespace
base=Path.home()/'Baxxhy/BugReproduce'
manifest=json.loads((base/'bench_preflight/bench_manifest.json').read_text())
assert manifest['host']==sys.argv[1]
tested=0
for rel,sha in manifest['files'].items():
 p=base/rel
 assert hashlib.sha256(p.read_bytes()).hexdigest()==sha
 if p.name=='bench_guard.py':
  spec=importlib.util.spec_from_file_location('guard',p)
  mod=importlib.util.module_from_spec(spec)
  spec.loader.exec_module(mod)
  for ds in ['tdd','swt']:
   for iid,case in manifest['cases'][ds].items():
    mod.check_image(SimpleNamespace(attrs={'Image':case['image']}),ds,iid)
  i='astropy__astropy-12907'
  for ds,wrong in [('swt',manifest['cases']['tdd'][i]['image']),('tdd',manifest['cases']['swt'][i]['image']),('swt','sha256:'+'0'*64),('tdd',None)]:
   try:mod.check_image(SimpleNamespace(attrs={'Image':wrong}),ds,i)
   except RuntimeError as e:assert 'Benchmark image mismatch' in str(e)
   else:raise AssertionError((rel,ds,wrong))
  tested+=1
 if p.name=='official_generation_container.py':
  src=p.read_text()
  assert src.count('check_image(container, "swt"')==2 and src.count('check_image(container, "tdd"')==1
 if p.name=='swtbench_runtime_compat.py':
  src=p.read_text()
  assert 'check_image(container, "swt", instance_id)' in src and 'runtime_dependency_repair.json' in src
 if p.name=='run_evaluation.py':assert 'check_image(container, "tdd", instance_id)' in p.read_text()
print(sys.argv[1],tested,'copies',725*tested,'matching IDs',4*tested,'wrong IDs rejected')
