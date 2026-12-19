import json,sys,subprocess,tempfile
from pathlib import Path
root=Path.home()/'Baxxhy/BugReproduce'
doc=json.loads((root/'bench_preflight/bench_manifest.json').read_text())
for name in doc['files']:
 if not name.endswith('/official_generation_container.py'):continue
 for ds in ['tdd','swt']:
  row=next(x for x in json.loads((root/doc['datasets'][ds]).read_text()) if x['instance_id']=='astropy__astropy-12907')
  req={k:row[k] for k in ['instance_id','repo','version']}
  req['base_commit']='0'*40
  with tempfile.TemporaryDirectory() as d:
   f=Path(d)/'request.json'
   f.write_text(json.dumps(req))
   cmd=[sys.executable,'-B',str(root/name),'--dataset',ds,'--request',str(f),'--harness-root',d,'--source-repo',d,'--log-path',d+'/out/log']
   out=subprocess.run(cmd,capture_output=True,text=True,timeout=180,cwd=d)
   assert out.returncode!=0 and 'Benchmark request commit mismatch: '+ds+'/'+row['instance_id'] in out.stderr and not (Path(d)/'out').exists(),out.stderr[-500:]
   print(name,ds,'rejected',flush=True)
