from maskinfo import *
child="""import ast,json,sys,re
from pathlib import Path
info=json.load(sys.stdin);targets=info['targets']
def value(t):
 if isinstance(t,ast.Constant):return type(t.value).__name__
 if isinstance(t,(ast.Tuple,ast.List,ast.Dict,ast.Set)):return type(t).__name__
 if isinstance(t,ast.Call):return ast.unparse(t.func)[:60]+'()'
 return '?'
report=dict(files=0,errors=0,calls=[],defs=[])
for f in sorted(Path('.').rglob('*.py')):
 if f.is_symlink() or any(p.startswith('.') for p in f.parts):continue
 try:t=ast.parse(f.read_bytes())
 except (ValueError,SyntaxError,UnicodeError):
  report['errors']+=1;continue
 report['files']+=1
 parents={x:y for y in ast.walk(t) for x in ast.iter_child_nodes(y)}
 def context(n):
  q=[]
  while n in parents:
   n=parents[n]
   if isinstance(n,ast.With):q.extend(ast.unparse(x.context_expr)[:170] for x in n.items)
   if isinstance(n,(ast.FunctionDef,ast.AsyncFunctionDef)):
    q.append(n.name);break
  return q
 for n in ast.walk(t):
  if isinstance(n,(ast.FunctionDef,ast.AsyncFunctionDef)) and n.name in targets:
   report['defs'].append([str(f),n.lineno,n.name])
  if not isinstance(n,ast.Call):continue
  key=getattr(n.func,'attr',getattr(n.func,'id',None))
  if key not in targets:continue
  report['calls'].append(dict(context=context(n),file=str(f),line=n.lineno,name=key,receiver=(ast.unparse(n.func.value)[:100] if isinstance(n.func,ast.Attribute) else ''),test=any(p in ['test','tests'] or p.startswith('test_') for p in f.parts),args=[value(a) for a in n.args],kw={a.arg or '**':value(a.value) for a in n.keywords}))
print(json.dumps(report))"""
wrapper=init+"""
sp.run(['git','apply','--whitespace=nowarn','-'],input=d.pop('patch'),text=True,check=True)
out=sp.run([sys.executable,'-B','-c',d['child']],input=json.dumps(dict(targets=d['targets'])),capture_output=True,text=True,timeout=180,check=True)
print(out.stdout.strip())
"""
def play(item):
 import ast
 i,p=item;keys=set()
 for k,r in read('suites.json').items():
  if k.rsplit('_',1)[0]!=i:continue
  for node in ast.parse(r['code']).body:
   if isinstance(node,ast.Assign) and ast.unparse(node.targets[0])=='target':keys.add(node.value.attr)
 o=run(i,dict(child=child,patch=p,targets=sorted(keys)),wrapper)
 return dict(instance=i,mask=hashlib.sha256(p.encode()).hexdigest(),targets=sorted(keys),**o)
with cf.ThreadPoolExecutor(3) as ex:
 for r in ex.map(play,sorted(masks().items())):print(json.dumps(r),flush=True)
