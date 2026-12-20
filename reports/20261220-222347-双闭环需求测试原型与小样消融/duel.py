from formal import *
import os,subprocess as sp,hashlib
from agent import sha
def plan(k,inner):
 return read(Path('.work')/k/(('fix' if inner and needs(k) else '')+'plan.json'))
def ground(k):
 pr=(surface(True) if needs(k) else surface())[k]
 src=plan(k,True)['src']
 return not pr['errors'] and any(isinstance(n,ast.Call) for n in ast.walk(ast.parse(without(src,'accept'))))
def material(k,a,after=False):
 p=plan(k,True);outer=a=='Dual';pred=p['outer'] if outer else base(p['src'])
 verdict={v['i']:v['allow'] for v in p['rulings']}
 path=Path('.work')/k/(a+'rev.json')
 if after and path.exists():
  rev=read(path);pred=rev['pred']
  verdict.update({v['i']:v['allow'] for v in rev['recheck']})
 world={}
 for c in p['rows']:
  i=c['i'];v=positive(c,verdict.get(i),outer)
  if not v:continue
  for j,y in enumerate(v):world[f'{i}_p{j}']=y
  # Never use a disputed alternative as a negative just because Inner lacks a ruling.
  if canon(c['bad']) not in map(canon,[c['a'],c['b']]):world[f'{i}_n']=c['bad']
 return world,pred
def packet(src,items):
 code=src+'\n'
 for name,i in items.items():
  code+=f"\ndef test_scenario_{name}():\n    y = observe({i})\n    assert accept({i}, y) is True, 'observation rejected'\n"
 compile(code,'suite','exec')
 return dict(code=code,cases=list(items))
def duel(after):
 t=time.monotonic();pool={}
 for k in read('.inputs'):
  pool[k]={}
  for a in ('Inner','Dual'):
   w,pred=material(k,a,after)
   # One scenario per projection. No live project import in proxy runs.
   src=pred+'\n';names={}
   for name,y in w.items():
    names[name]=repr(name)
   src+=f"\ndef observe(i):\n    return {w!r}[i]\n"
   packet0=packet(src,names)
   packet0['code']=re.sub(r"accept\('([0-5])_[np]\d*', y\)",r'accept(\1, y)',packet0['code'])
   pool[k][a]=packet0
 os.environ.pop('DOCKER_CONTEXT',None);os.environ['DOCKER_HOST']='unix:///run/mutate-docker.sock'
 assert sp.check_output(['docker','info','--format','{{.DockerRootDir}}'],text=True).strip()=='/root/lby-docker'
 img='sha256:7b6aaa1e68b6b3e367a3748078e123ed19bd7312208b4dd79e1ca401a95f02e6'
 cmd=['docker','run','--rm','--pull=never','--network','none','-i','--user','65534:65534','--read-only','--tmpfs','/tmp:rw,exec,size=256m','--cap-drop=ALL','--security-opt','no-new-privileges','--memory=1g','--cpus=2','--pids-limit=128','-w','/tmp','-e','HOME=/tmp',img,'python','-B','-c',Path('inside.py').read_text()]
 results=json.loads(sp.check_output(cmd,input=json.dumps(pool),text=True,timeout=300))
 for k in pool:
  for a,v in pool[k].items():
   assert set(results[k][a])==set(v['cases'])
   assert not any('collection' in z for z in results[k][a].values()),results[k][a]
 prefix='修复后' if after else '修复前'
 dump(prefix+'代理-12-20.json',pool);dump(prefix+'对弈-12-20.json',results)
 print(prefix,'seconds',round(time.monotonic()-t,2),flush=True)
def conflicts(o):
 return [n for n,s in o.items() if s!=('reject' if n.endswith('_n') else 'pass')]
def revise(k,r):
 p=plan(k,True);folder=Path('.work')/k
 cache={}
 for a,o in read('修复前对弈-12-20.json')[k].items():
  bad=conflicts(o)
  if not bad:continue
  w,pred=material(k,a);recheck=[]
  if a=='Dual':
   ids={int(n[0]) for n in bad if '_p' in n}
   qs=[q for q in p['formal']['witness'][:3] if q['i'] in ids]
   if qs:recheck=judge(k,r,'reverse',qs,{n:w[n] for n in bad})
   dump(folder/(a+'rev.json'),dict(recheck=recheck,pred=pred))
   w,_=material(k,a,True)
  body=dict(r,src=without(p['src'],'accept'),predicate=pred,failed_checks={n:o[n] for n in bad},expected={n:y for n,y in w.items() if '_p' in n},must_reject={n:y for n,y in w.items() if '_n' in n},rulings=recheck)
  key=sha(json.dumps(body))
  if key not in cache:
   cache[key]=ask(folder,a+'repair',"""Return only def accept(i, y): pure Python total bool, builtins only. Repair counterexamples from simulated observations. Keys start with scenario index, p marks plausible positives; n marks negative. Prioritize legitimate positives; generalize with relational or structural assertions justified by the public requirement. Do not hardcode negative lists. Preserve working tests. No imports or markdown.""",body,predicate)
  dump(folder/(a+'rev.json'),dict(recheck=recheck,pred=cache[key]))
  print(k,a,bad,flush=True)
if __name__=='__main__':
 if 'after' in sys.argv:duel(True)
 else:duel(False);launch(revise)
