"""Offline only. Never imported by generation."""
from report import *
import grade as g
import concurrent.futures as cf,types,time
from model import save
def activate():
 g.guard()
 assert len(Path('delivery.sha256').read_text().splitlines())==480
 g.groups={}
 for line in Path(os.environ['G'],'data/full_set.jsonl').open():
  rec=json.loads(line);g.groups.setdefault(rec['instance_id'],[]).append(rec)
def clone(fn,**kw):return types.FunctionType(fn.__code__,dict(fn.__globals__,**kw))
def isolate(a,k):
 path=Path('.isolated',a,k+'.json')
 if path.exists():return
 raw=scores(a,k);v=raw['results']['final'];sg=bench(k)=='SG';r=cases(k,a,v)
 src=(directory(a,k)/'final.py').read_text();assert hashlib.sha256(src.encode()).hexdigest()==raw['sha']['final']
 good,bad,ok=('gold',k.rsplit('_',1)[1],'pass') if sg else ('head','base','passed')
 names=sorted(set(v[good]['tests'])|set(v[bad]['tests']))
 out={};allsets={}
 if sg:
  driver=g.checksrc.replace('exec(sys.stdin.read(),ns)','chosen,src=sys.stdin.read().split("\\n",1);exec(src,ns)').replace('for i,c in enumerate(cases):','for i,c in enumerate(cases):\n        if str(i)!=chosen:continue')
  assert 'if str(i)!=chosen' in driver
  inst=k.rsplit('_',1)[0]
  narrow={inst:[z for z in g.groups[inst] if z['spec']['spec_id']==bad]}
  pair=clone(g.score_sg,groups=narrow,checksrc=driver)
  full=clone(g.score_sg,checksrc=driver)
  for n in names:
   single=n+'\n'+src
   trial=pair(k,{'one':single})['one']
   if trial[good]['tests'].get(n)==ok and trial[bad]['tests'].get(n) not in (None,ok):
    trial=full(k,{'one':single})['one']
   out[n]=trial
 else:
  recorder="""class Recorder:
    def pytest_collection_modifyitems(self,items):
        target=json.loads(open('/tmp/test_delivery.py').readline()[1:])
        items[:]=[t for t in items if t.nodeid.partition('::')[-1]==target]
"""
  driver=g.original.replace('class Recorder:',recorder)
  assert 'pytest_collection_modifyitems' in driver
  if names:out=clone(g.score_te,original=driver)(k,{n:'#'+json.dumps(n)+'\n'+src for n in names})
 passed=[]
 for n,u in out.items():
  if set(u)==set(v) and all(set(z['tests'])=={n} for z in u.values()) and cases(k,a,u)['strict']:passed.append(n)
 save(path,dict(sha=raw['sha']['final'],wins=passed,items=out))
 print(a,k,len(names),len(passed),flush=True)
def table():
 z=[];items=[]
 for a in arms:
  for k in keys:
   v=scores(a,k)['results']['final'];t=cases(k,a,v)
   raw=read(Path('.isolated',a,k+'.json'));good,bad,ok=('gold',k.rsplit('_',1)[-1],'pass') if '__' in k else ('head','base','passed')
   fixed=int(not t['strict'] and bool(raw['wins']))
   eligible=[n for n,y in v[good]['tests'].items() if y==ok and (v[bad]['tests'].get(n) not in [None,ok] if '__' in k else v[bad]['tests'].get(n)=='failed') and all(m['tests'].get(n)==ok for name,m in v.items() if name not in [good,bad])]
   for n,u in raw['items'].items():
    items.append(dict(**meta(k,a),node=hashlib.sha256(n.encode()).hexdigest(),ref=u[good]['tests'].get(n,'missing'),other=u[bad]['tests'].get(n,'missing'),versions=len(u),win=int(n in raw['wins'])))
   z.append(dict(**meta(k,a),strict=t['strict'],hit=t['hit'],matrix_candidate=int(bool(eligible)),isolated=len(raw['items']),confirmed=fixed,oracle=t['strict']+fixed,remaining=1-t['strict']-fixed,restored_existing_hit=fixed*t['hit']))
 dump('oracle',z);dump('isolated_cases',items)
 for a in arms:
  for b in ['SG','TE']:
   u=[r for r in z if r['arm']==a and r['bench']==b]
   print(a,b,*(sum(r[h] for r in u) for h in ['strict','hit','isolated','confirmed','restored_existing_hit','oracle','remaining']))
if __name__=='__main__':
 activate()
 jobs=[(a,k) for a in ['B2','Previous','B0','B1'] for k in keys]
 with cf.ThreadPoolExecutor(8) as pool:
  results=[pool.submit(isolate,*j) for j in jobs]
  for f in results:f.result()
 table()
