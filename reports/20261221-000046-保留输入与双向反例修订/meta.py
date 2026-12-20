from sgbase import *
script=init+"""
import ast,inspect,contextlib,os
out={}
with open(os.devnull,'w') as dev,contextlib.redirect_stdout(dev),contextlib.redirect_stderr(dev):
 for k,v in d['tasks'].items():
  m={'__name__':'certificate'}
  exec(compile(v['code'],'suite','exec'),m)
  t=m['target'];mod=inspect.getmodule(t);path=os.path.realpath(mod.__file__)
  assert path.startswith('/root/my_repo/') or path.startswith('/testbed/'),path
  owner=getattr(mod,t.__qualname__.split('.')[0],None)
  info={}
  if isinstance(owner,type):
   for a in sorted(set(n.attr for n in ast.walk(ast.parse(v['code'])) if isinstance(n,ast.Attribute))):
    try:info[a]=str(inspect.signature(inspect.getattr_static(owner,a)))[:230]
    except Exception:pass
  out[k]=dict(path=path,sig=str(inspect.signature(t)),owner=str(owner),mro=[a.__name__ for a in getattr(owner,'__mro__',[])],methods=info,n=sum(1 for c in m['build_cases']()))
print('META='+json.dumps(out))
"""
for prefix in ('Netflix__','mwaskom__'):
 pool={k:r for k,r in read('sgin.json').items() if k.startswith(prefix)}
 i=next(iter(pool)).rsplit('_',1)[0]
 for t in range(300):
  if sp.run(['docker','image','inspect',images[i]],capture_output=True).returncode==0:break
  time.sleep(4)
 print(json.dumps(run(i,dict(tasks=pool),script.replace("'META='+",""))),flush=True)
