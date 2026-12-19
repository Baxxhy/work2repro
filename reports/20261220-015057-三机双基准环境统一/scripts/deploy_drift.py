from pathlib import Path
import sys,os,json,hashlib,shutil
root=Path.home()/'Baxxhy/BugReproduce'
manifest=root/'bench_preflight/bench_manifest.json'
doc=json.loads(manifest.read_text())
assert doc['host']==sys.argv[1]
def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def intact():
 for name,expected in doc['files'].items():
  if digest(root/name)!=expected:raise RuntimeError(name)
intact()
changes={}
for name in doc['files']:
 p=root/name
 if p.name not in ('bench_guard.py','official_generation_container.py'):continue
 s=p.read_text()
 if p.name=='bench_guard.py':
  if 'def _active_files(' in s:
   if 'def _stable_read(' in s:continue
   s=s[:s.index('# Check only the active installation.')].rstrip()+'\n'
  else:
   a='    os.environ.pop("DOCKER_CONTEXT", None)'
   b='    pinned = json.loads(path.read_text())["cases"][dataset].get(iid)'
   assert s.count(a)==s.count(b)==1,p
   s=s.replace(a,'''    root = Path.home() / "Baxxhy/BugReproduce"
    doc = json.loads((root / "bench_preflight/bench_manifest.json").read_text())
    _active_files(root, doc, Path(__file__).absolute())
'''+a).replace(b,'''    doc = json.loads(path.read_text())
    if manifest_path is None:
        root = path.parent.parent
        _active_files(root, doc, Path(__file__).absolute())
        _active_case(root, doc, dataset, iid)
    pinned = doc["cases"][dataset].get(iid)''')
  s+='\n'+Path('drift_checks.py').read_text()
 else:
  if 'check_request(args.dataset, request)' in s:continue
  a='    request = _load_request(args.request)'
  assert s.count(a)==1,p
  s=s.replace(a,a+'''
    from brt6.runtime.bench_guard import check_request
    check_request(args.dataset, request)''')
 compile(s,name,'exec')
 changes[p]=s
print(doc['host'],len(changes),flush=True)
if '--apply' not in sys.argv or not changes:sys.exit(0)
backup=Path('before_drift5')
def replace(p,s):
 temp=p.with_suffix('.drift4tmp')
 temp.write_text(s)
 shutil.copymode(p,temp)
 os.replace(temp,p)
for p in [*changes,manifest]:
 b=backup/p.relative_to(root)
 b.parent.mkdir(parents=True,exist_ok=True)
 if b.exists():assert digest(b)==digest(p)
 else:shutil.copy2(p,b)
intact()
written=[]
try:
 for p in sorted(changes,key=lambda p:p.name!='bench_guard.py'):
  replace(p,changes[p])
  written.append(p)
  doc['files'][str(p.relative_to(root))]=digest(p)
 intact()
 replace(manifest,json.dumps(doc,sort_keys=True,indent=2))
except BaseException:
 for p in reversed(written):replace(p,(backup/p.relative_to(root)).read_text())
 raise
