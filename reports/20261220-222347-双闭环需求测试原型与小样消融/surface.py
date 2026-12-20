"""Read-only public surface. No test imports or target method execution. Called inside offline images."""
import sys,json,ast,inspect,importlib,contextlib,os,warnings,types
def chain(node):
 if isinstance(node,ast.Name):return [node.id]
 if isinstance(node,ast.Attribute):
  p=chain(node.value);return p+[node.attr] if p else []
 return []
def probe(src):
 tree=ast.parse(src);objs={};errors=[];info={};bindings=[]
 def desc(n,o):
  if n in info:return
  try:s=str(inspect.signature(o))
  except Exception:s=''
  info[n]=s[:340] if s else type(o).__name__
 for a in ast.walk(tree):
  if not isinstance(a,(ast.Import,ast.ImportFrom)):continue
  for alias in a.names:
   n=alias.asname or (alias.name.split('.')[0] if isinstance(a,ast.Import) else alias.name)
   try:
    if isinstance(a,ast.Import):obj=importlib.import_module(alias.name if alias.asname else n)
    else:
     mod=importlib.import_module(a.module)
     try:obj=getattr(mod,alias.name)
     except AttributeError:obj=importlib.import_module(a.module+'.'+alias.name)
    objs[n]=obj;desc(n,obj)
   except Exception as e:errors.append([n,'import',type(e).__name__])
 for a in ast.walk(tree):
  if not isinstance(a,ast.Call):continue
  p=chain(a.func)
  if not p or p[0] not in objs:continue
  x=objs[p[0]];n='.'.join(p)
  try:
   for name in p[1:]:x=getattr(x,name)
  except AttributeError:
   errors.append([n,'missing']);continue
  desc(n,x)
  if any(isinstance(v,ast.Starred) for v in a.args) or any(k.arg is None for k in a.keywords):continue
  try:s=inspect.signature(x)
  except (ValueError,TypeError):continue
  try:s.bind(*([None]*len(a.args)),**{k.arg:None for k in a.keywords}); bindings.append(n)
  except TypeError as e:errors.append([n,'bind',str(e)[:120]])
 return dict(public=info,bindings=sorted(set(bindings)),errors=errors)
pool=json.load(sys.stdin)
with open(os.devnull,'w') as dev, contextlib.redirect_stdout(dev),contextlib.redirect_stderr(dev),warnings.catch_warnings():
 warnings.simplefilter('ignore')
 res={k:probe(src) for k,src in pool.items()}
print(json.dumps(res))
