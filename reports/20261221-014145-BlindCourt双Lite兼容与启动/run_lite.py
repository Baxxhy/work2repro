from pre import *
from blindcourt.models import BaseFailureTrace,ClauseVerdict
import traceback,fcntl,threading
remote='/root/Baxxhy/work2/benchmarks/SpecGuardBench/blind-1221-014145'
def execute(k,packet,score=False):
 a=[sys.executable,'-B','te_eval.py']+(['--score'] if score else [])
 run=sp.run(a,input=json.dumps({k:packet}),capture_output=True,text=True,timeout=2450)
 if run.returncode:raise RuntimeError('TE execution '+run.stderr[-650:])
 out={side:x[k] for task,side,x in map(json.loads,run.stdout.splitlines()) if task==k}
 assert 'base' in out and (not score or 'head' in out)
 return out
def sg(k,code,mode,**kw):
 a=['ssh','-o','ClearAllForwardings=yes','-o','ConnectTimeout=25','-o','ServerAliveInterval=25','4x3090','cd '+remote+' && python3 -B sg_eval.py']
 p=sp.run(a,input=json.dumps(dict(key=k,code=code,mode=mode,**kw)),text=True,capture_output=True,timeout=1950)
 if p.returncode:raise RuntimeError('SG execution '+p.stderr[-650:])
 return json.loads(p.stdout)
def crashed(x):
 return bool(x['collection']) or x['rc'] not in [0,1] or not x['items'] or any(t[0]=='error' for t in x['items'].values())
class Real:
 def __init__(self,k):self.k=k;self.cache={};self.seen={}
 def evaluate_witnesses(self,code,ws):
  if not ws:return []
  if code in self.cache:return self.cache[code]
  k=self.k;ret=[];usable=[]
  for w in ws:
   try:
    if not w.input_binding or w.observable!='return':raise ValueError('no observable binding')
    ast.literal_eval(w.value_expr)
    b=ast.parse('_('+w.input_binding+')',mode='eval').body
    for node in list(b.args)+[q.value for q in b.keywords]:ast.literal_eval(node)
    usable.append(w)
   except Exception:ret.append(ClauseVerdict('<unbound>',w.witness_id,w.kind,None,None,'unsupported_channel_or_binding'))
  if usable:
   instrument=P('instrument.py').read_text()
   if isSG(k):
    raw=sg(k,code,'masked',instrument=instrument,witnesses=list(map(asdict,usable)))['masked']
   else:
    q={w.witness_id:dict(code=code,w=asdict(w),instrument=instrument) for w in usable}
    raw=execute(k,q)['base']
   self.seen[sha(code)]=raw
   for w in usable:
    rec=raw.get(w.witness_id,{})
    if isSG(k):states={'check_case['+n+']':v for n,v in rec.items() if n.isdecimal()}
    else:states={n:('pass' if v[0]=='pass' else 'reject' if v[0]=='fail' and ('assert' in v[1].lower() or 'AssertionError' in v[1]) else 'unknown') for n,v in rec.get('items',{}).items()}
    for n,state in (states or {'<no-match>':'unobserved'}).items():
     flag='weak_assertion' if w.kind=='y_minus' and state=='pass' else 'over_constrained' if w.kind=='y_plus' and state=='reject' else None
     ret.append(ClauseVerdict(n,w.witness_id,w.kind,dict(pass_=True,reject=False).get('pass_' if state=='pass' else state),flag,state))
  self.cache[code]=ret
  return ret
class Cached(Model):
 def build_blind_epistemic_partition(self,spec):return self.raw
 def refine_tests(self,*args,**kwargs):
  self.stage='refine'
  return super().refine_tests(*args,**kwargs)
def task(k):
 f=folder(k);f.mkdir(parents=True,exist_ok=True)
 if (f/'done.json').exists():return
 log(k,'begin')
 b=Cached(k);s=get_spec(k)
 b.raw=Model(k).build_blind_epistemic_partition(s)
 ker=Kernel();p=ker.filter_and_certify(s,b.raw)
 if not (f/'draft.json').exists():prepare(k)
 draft=read(f/'draft.json')['code'];base=None;failures=[]
 if not isSG(k):
  for n in range(3):
   base=execute(k,{'initial':dict(code=draft)})['base']['initial']
   dump(f/('base'+str(n)+'.json'),base)
   if not crashed(base):break
   if n==2:raise RuntimeError('base failed to collect/setup '+str(base)[:320])
   b.stage='setup'+str(n)
   draft=b._invoke('Repair import or setup problems in this pytest draft for the given version. Keep inputs and semantic assertions. No skipping or swallowing errors. Use direct package imports. Current directory is repository root. Return Python only.\n'+s.requirement+'\n'+draft+'\n'+str(base)[:850])
  for name,v in base['items'].items():
   if v[0]=='fail':failures.append(BaseFailureTrace(name.split('[')[0],'AssertionError' if 'assert' in v[1].lower() else 'Failed',v[1]))
 log(k,'harness',len(p.y_plus_witnesses),len(p.y_minus_witnesses),len(failures))
 probes=Real(k)
 r=BlindCourtHarness(b,kernel=ker,sandbox=probes,max_rounds=1).run(s,initial_test_code=draft,base_failures=failures)
 accepted=r.acceptance_suite
 if not accepted.strip():raise ValueError('empty acceptance')
 if isSG(k) and not {'build_cases','check_case'}<={n.name for n in ast.parse(accepted).body if isinstance(n,ast.FunctionDef)}:raise ValueError('factory missing')
 if not isSG(k) and accepted!=draft:
  check=execute(k,{'candidate':dict(code=accepted)})['base']['candidate']
  if crashed(check):
   r.rollbacks.append(dict(reason='candidate_setup_failed'))
   accepted=draft;r.acceptance_suite=draft;r.exploratory_suite=''
 dump(f/'review.json',r.to_dict());dump(f/'witness-trace.json',probes.seen)
 (f/'acceptance.py').write_text(accepted);(f/'exploratory.py').write_text(r.exploratory_suite)
 frozen=sha(accepted);dump(f/'frozen.json',dict(sha256=frozen))
 log(k,'frozen',frozen[:10])
 if isSG(k):
  out=sg(k,accepted,'score')
  dump(f/'evaluation.json',out)
  gold=out['gold'];target=out[k.rsplit('_',1)[1]]
  assert all(len(a)>0 and a[0][0] not in ['build_error','runtime_error'] for a in out.values()),'factory load failed'
  info=dict(cases=len(gold),correct_pass=sum(a[0]=='pass' for a in gold),variants=len(out)-1,target_reject=sum(a[0]=='reject' for a in target),correct_errors=sum(a[0]=='error' for a in gold))
 else:
  out=execute(k,{'final':dict(code=accepted)},True);dump(f/'evaluation.json',out)
  x=out['base']['final'];y=out['head']['final']
  if crashed(x) or crashed(y) or x['items'].keys()!=y['items'].keys():raise RuntimeError('collection or pairing error')
  info=dict(cases=len(x['items']),base_pass=sum(v[0]=='pass' for v in x['items'].values()),head_pass=sum(v[0]=='pass' for v in y['items'].values()),f2p=sum(v[0]=='fail' and y['items'][t][0]=='pass' for t,v in x['items'].items()))
 assert sha((f/'acceptance.py').read_text())==frozen
 info.update(task=k,repo=db[k]['repo'],model=b.model,source='masked_lite_codex' if isSG(k) else 'fresh',metrics=r.metrics,accepted_sha=frozen,completed=time.strftime('%Y-%m-%d %H:%M:%S'))
 dump(f/'done.json',info);log(k,'DONE',info['cases'])
def safe(k):
 try:task(k)
 except Exception as e:
  log(k,'RETRY_PENDING',type(e).__name__,str(e)[-180:]);dump(folder(k)/'history_error.json',dict(error=traceback.format_exc()))
def launch(keys,workers):
 with cf.ThreadPoolExecutor(workers) as pool:list(pool.map(safe,keys))
if __name__=='__main__':
 mode=sys.argv[1];lock=open('.lock-'+mode,'w');fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
 keys=list(read('queue.json'))
 if mode=='pilot':launch(pilot,6)
 else:
  assert mode in ('sg','te')
  keys=[k for k in keys if isSG(k)==(mode=='sg')]
  if mode=='sg':
   # Begin with the installed repositories while other Lite images are restored.
   keys.sort(key=lambda k:0 if k.startswith(('mlflow__','pypa__','Netflix__','pandas-dev__','mwaskom__','pydantic__','astropy__')) else 2 if 'scikit' in k else 1)
  for n in range(3):
   todo=[k for k in keys if not (folder(k)/'done.json').exists()]
   if not todo:break
   log(mode,'pass',n+1,'remaining',len(todo));launch(todo,2 if mode=='sg' else 3)
   if not all((folder(k)/'done.json').exists() for k in keys):time.sleep(45)
  log(mode,'finished',len(keys),'unresolved',sum(not (folder(k)/'done.json').exists() for k in keys))
