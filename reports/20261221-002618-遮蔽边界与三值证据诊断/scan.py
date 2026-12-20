from maskinfo import *
script=init+"""
sp.run(['git','apply','--whitespace=nowarn','-'],input=d['patch'],text=True,check=True)
import ast,os,inspect,contextlib
from pathlib import Path
q={}
for f in d['files']:
 if not Path(f).is_file() or not f.endswith('.py'):continue
 s=Path(f).read_text();t=ast.parse(s)
 for n in ast.walk(t):
  if not isinstance(n,(ast.FunctionDef,ast.AsyncFunctionDef)):continue
  b=n.body[int(isinstance(n.body[0],ast.Expr) and isinstance(n.body[0].value,ast.Constant) and isinstance(n.body[0].value.value,str)):]
  if not b or isinstance(b[0],(ast.Pass,ast.Raise)) or any('NotImplementedError' in ast.unparse(v) for v in b[:1]):
   q[f+':'+str(n.lineno)]=[n.name,ast.unparse(b[0])[:90] if b else None]
for k,r in d['pool'].items():
 m={'__name__':'certificate'}
 try:
  with open(os.devnull,'w') as z,contextlib.redirect_stdout(z):
   exec(compile(r['code'],'suite','exec'),m)
  target=m['target'];mod=inspect.getmodule(target)
  q[k]=[mod.__file__,target.__qualname__,str(inspect.signature(target)),inspect.getsource(target).strip()[-135:]]
 except Exception as e:q[k]=[type(e).__name__,str(e)[:90]]
print(json.dumps(q))
"""
def go(pair):
 i,p=pair
 files=[q[6:] for q in p.splitlines() if q.startswith('+++ b/')]
 tasks={k:r for k,r in read('suites.json').items() if k.rsplit('_',1)[0]==i}
 print(json.dumps([i,run(i,dict(patch=p,pool=tasks,files=files),script)]),flush=True)
with cf.ThreadPoolExecutor(3) as e:list(e.map(go,masks().items()))
