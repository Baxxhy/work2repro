from oracle import *
from backend import Box
scanner=r"""
import os,ast,re,json,sys
terms=set(json.loads(sys.argv[1]))
roots={}
for d,dirs,files in os.walk('.'):
 dirs[:]=[x for x in dirs if not x.startswith('.') and x not in ('build','venv','node_modules')]
 for name in files:
  file=os.path.join(d,name)[2:]
  if not name.endswith('.py') or not re.search(r'(^|/)(tests?/|test_|conftest|[^/]+_test\.py)',file) or os.path.islink(file):continue
  try:
   src=open(file,encoding='utf8').read()
   if not any(t in src for t in terms):continue
   tree=ast.parse(src)
  except Exception:continue
  for call in ast.walk(tree):
   if isinstance(call,ast.Call):
    sym=getattr(call.func,'id',getattr(call.func,'attr',''))
    if sym in terms:
     roots.setdefault(file,[]).append([sym,call.lineno,src.splitlines()[call.lineno-1].strip()[:125]])
print(json.dumps(roots))
"""
def job(k):
 path=Path('.examples',k+'.json')
 if path.exists():return
 terms={s for e in catalog[k]['entries'] for s in e.split(':')[-1].split('.') if not s.startswith('__')}
 if not terms:save(path,{});return
 box=Box(g.envs[k],Path('.examples/runs',k),'__' in k)
 try:
  r=box.raw('python','-c',scanner,json.dumps(sorted(terms)))
  assert not r.returncode,r.stderr[-120:]
  save(path,json.loads(r.stdout))
 finally:box.close()
def examples():
 z=[]
 for k in keys:
  files=read(Path('.examples',k+'.json'))
  for a in arms:
   p=directory(a,k);ev=list(map(json.loads,(p/'events.jsonl').open()))
   ends={e['id']:str(e['output']) for e in ev if e['kind']=='end'}
   exacts=set();searched=set();readfiles=set()
   for e in ev:
    if e['kind']!='start':continue
    res=ends.get(e['id'],'')
    for f,calls in files.items():
     if f in res:searched.add(f)
     if e['name']=='read_file' and e['inputs']['file_path'].endswith('/'+f) and res.startswith('@@ lines '):
      readfiles.add(f)
      m=re.match(r'@@ lines (\d+)-(\d+)',res)
      if m and any(int(m[1])<=n<=int(m[2]) and l in res for s,n,l in calls if l):exacts.add(f)
     elif e['name'] in ('grep','execute') and f in res and any(l in res for s,n,l in calls if len(l)>12):exacts.add(f)
   z.append(dict(**meta(k,a),candidates=len(files),read_files=len(readfiles),matched=len(exacts),searched=len(searched),found=int(bool(searched|readfiles|exacts))))
 dump('example_access',z)
if __name__=='__main__':
 activate()
 with cf.ThreadPoolExecutor(5) as pool:list(pool.map(job,keys))
 examples()
