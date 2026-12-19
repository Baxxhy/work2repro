import json,sys,hashlib,importlib.util,tempfile,os
from pathlib import Path
from types import SimpleNamespace
base=Path.home()/'Baxxhy/BugReproduce'
mp=base/'bench_preflight/bench_manifest.json'
manifest=json.loads(mp.read_text())
assert manifest['host']==sys.argv[1]
results={'host':sys.argv[1],'manifest_sha256':hashlib.sha256(mp.read_bytes()).hexdigest(),'positive':0,'negative':{},'copies':0,'generation':0}
def reject(key,call,pattern):
 try:call()
 except RuntimeError as e:
  if pattern not in str(e):raise
 else:raise RuntimeError('accepted '+key)
 results['negative'][key]=results['negative'].get(key,0)+1
for rel,h in manifest['files'].items():
 p=base/rel
 assert hashlib.sha256(p.read_bytes()).hexdigest()==h
 if p.name=='official_generation_container.py':
  assert 'check_request(args.dataset, request)' in p.read_text()
  results['generation']+=1
 if p.name!='bench_guard.py':continue
 spec=importlib.util.spec_from_file_location('guard',p)
 mod=importlib.util.module_from_spec(spec)
 spec.loader.exec_module(mod)
 mod.bind()
 results['copies']+=1
 for ds in ('tdd','swt'):
  path=base/manifest['datasets'][ds]
  data=json.loads(path.read_text())
  for row in data:
   iid=row['instance_id']
   case=manifest['cases'][ds][iid]
   mod.check_image(SimpleNamespace(attrs={'Image':case['image']}),ds,iid)
   mod._active_case(base,manifest,ds,iid,row['base_commit'])
   results['positive']+=1
  reject('commit',lambda:mod.check_request(ds,dict(instance_id=iid,base_commit='0'*40)),'request commit mismatch')
  reject('image',lambda:mod.check_image(SimpleNamespace(attrs={'Image':'sha256:'+'0'*64}),ds,iid),'image mismatch')
  with tempfile.TemporaryDirectory() as folder:
   root=Path(folder)
   runtime=root/'sample/runtime'
   runtime.mkdir(parents=True)
   guard=runtime/'bench_guard.py'
   guard.write_bytes(p.read_bytes())
   wheel=runtime/'package.whl'
   wheel.write_bytes(b'valid')
   doc={'files':{str(x.relative_to(root)):hashlib.sha256(x.read_bytes()).hexdigest() for x in (guard,wheel)},'datasets':{ds:'bench.json'},'cases':manifest['cases']}
   def files():mod._active_files(root,doc,guard)
   files()
   stamp=wheel.stat()
   wheel.write_bytes(b'wrong')
   os.utime(wheel,ns=(stamp.st_atime_ns,stamp.st_mtime_ns))
   reject('same_size_restored_mtime',files,'file mismatch')
   wheel.unlink()
   reject('missing_wheel',files,'file mismatch')
   wheel.write_bytes(b'valid')
   files()
   def test():mod._active_case(root,doc,ds,iid)
   sample=root/'bench.json'
   sample.write_bytes(path.read_bytes())
   test()
   for field in ('patch','test_patch','base_commit'):
    orig=row[field]
    row[field]+='x'
    sample.write_text(json.dumps(data))
    reject(field,test,'data mismatch')
    row[field]=orig
   sample.write_text(json.dumps(data[:-1]))
   reject('missing_task',test,'list mismatch')
   sample.write_text(json.dumps(data+[row]))
   reject('duplicate_task',test,'Duplicate benchmark task')
   sample.write_bytes(path.read_bytes())
   test()
print(json.dumps(results,sort_keys=True))
