from sgbase import *
worker=init+"""
import inspect,contextlib,os,traceback,signal
def cut(x,level=0):
 if level>=3:return '...'
 if type(x) in (bool,int,float,str,type(None)):return str(x)[:65]
 if type(x) in (list,tuple):return [cut(a,level+1) for a in x[:6]]
 if isinstance(x,dict):return {str(k)[:45]:cut(v,level+1) for k,v in list(x.items())[:10]}
 return '<'+type(x).__name__+'>'
def info(t):
 try:return str(inspect.signature(t))[:500]
 except Exception:return ''
def timeout(*a):raise TimeoutError
signal.signal(signal.SIGALRM,timeout)
out={}
with open(os.devnull,'w') as sink,contextlib.redirect_stdout(sink),contextlib.redirect_stderr(sink):
 for k,src in d['code'].items():
  signal.alarm(40)
  try:
   m={'__name__':'certificate'}
   exec(compile(src,'suite','exec'),m)
   target=m.get('target')
   it=iter(m['build_cases']());names=[]
   for j,v in enumerate(it):
    ln=it.gi_frame.f_lineno if inspect.isgenerator(it) else 0
    names.append('line '+str(ln)+' '+json.dumps(cut(v),ensure_ascii=False)[:400])
    if j>=36:break
   out[k]={'ids':names,'sig':info(target)}
  except BaseException as e:out[k]={'error':type(e).__name__+' '+str(e)[:125]}
  finally:signal.alarm(0)
print(json.dumps(out))
"""
if __name__=='__main__':
 d=read('sgpool.json')
 def one(repo):
  keys=[k for k in d if k.startswith(repo)]
  i=keys[0].rsplit('_',1)[0]
  for _ in range(140):
   if sp.run(['docker','image','inspect',images[i]],capture_output=True).returncode==0:break
   time.sleep(5)
  o=run(i,dict(code={k:d[k]['code'] for k in keys}),worker)
  print(json.dumps([repo,o]),flush=True)
 with cf.ThreadPoolExecutor(4) as ex:list(ex.map(one,['pydantic','mlflow','pandas-dev','pypa']))
