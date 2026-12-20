"""Run only in offline ephemeral containers. Ternary outcomes, no target labels."""
import sys,os,json,signal,types,contextlib,copy,warnings
def alarm(*args):raise TimeoutError()
signal.signal(signal.SIGALRM,alarm)
def invoke(f,*args):
 try:
  signal.alarm(7)
  return f(*args)
 finally:signal.alarm(0)
def evaluate(source,no):
 name='probe_'+str(no)
 m=types.ModuleType(name);m.__file__=name+'.py';sys.modules[name]=m
 try:invoke(exec,compile(source,m.__file__,'exec',dont_inherit=True),m.__dict__)
 except BaseException as e:return dict(fatal=type(e).__name__)
 y=[];obs=[]
 for i in range(4):
  try:
   y.append(invoke(m.observe,i));obs.append('ok')
  except BaseException as e:
   obs.append(type(e).__name__);y.append(None)
 def check(i,j):
  if obs[j]!='ok':return '-'
  try:return '1' if invoke(lambda:bool(m.accept(i,copy.deepcopy(y[j])))) else '0'
  except BaseException:return 'E'
 order=[(i,i) for i in range(4)]+[(i,j) for i in range(4) for j in range(4) if i!=j]
 cells={(i,j):check(i,j) for i,j in order}
 return dict(observed=obs,matrix=[''.join(cells[i,j] for j in range(4)) for i in range(4)])
pool=json.load(sys.stdin)
with open(os.devnull,'w') as fd,contextlib.redirect_stderr(fd),contextlib.redirect_stdout(fd),warnings.catch_warnings():
 warnings.simplefilter('ignore')
 result={k:{a:evaluate(src,4*no+i) for i,(a,src) in enumerate(v.items())} for no,(k,v) in enumerate(pool.items())}
print(json.dumps(result),flush=True)
