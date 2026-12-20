"""Partial protocol checker. Unresolved calls are never declared invalid."""
from repo_index import sign
import ast,inspect,json,re
from functools import lru_cache
def bind(s,pos,kw,method=False):
 if any(v.split('.')[-1] not in ['staticmethod','classmethod','abstractmethod','final'] for v in s['decor']):return '?'
 if 'staticmethod' in s['decor']:method=False
 pos+=int(method)
 if pos>len(s['pos']) and not s['star']:return 'too many positional'
 if any(k in s['pos'][s['po']:pos] for k in kw):return 'duplicate keyword'
 if not s['ds'] and set(kw)-set(s['pos'][s['po']:]+s['kw']):return 'unknown keyword'
 if any(j<s['po'] or a not in kw for j,a in enumerate(s['pos'][:s['req']]) if j>=pos) or set(s['required'])-set(kw):return 'missing argument'
 return 'ok'
def sg(r,name):
 try:
  args=json.loads(name.split(' ',2)[2])
  if len(args['args'])>=6 or len(args['kwargs'])>=10:return [['target','?']]
  sig=sign(ast.parse('def f'+r['signature'].split(' -> ')[0]+': pass').body[0])
  return [['target',bind(sig,len(args['args']),list(args['kwargs']))]]
 except Exception:return [['target','?']]
def te(r,name,idx):
 tree=ast.parse(r['code']);funcs=idx['functions'];classes=idx['classes'];links={}
 for n in tree.body:
  if isinstance(n,ast.ImportFrom):
   for a in n.names:links[a.asname or a.name]=a.name
 case=next(n for n in ast.walk(tree) if isinstance(n,(ast.FunctionDef,ast.AsyncFunctionDef)) and n.name==name.split('[',1)[0].split('::')[-1])
 protected=set();env={};calls=[]
 for v in ast.walk(case):
  if isinstance(v,(ast.Try,ast.With)):protected.update(ast.walk(v))
 def lookup(cls,attr,seen=()):
  info=classes.get(cls)
  if not info or cls in seen:return None
  if attr in info['methods']:return info['methods'][attr]
  if attr in info['attrs'] or info['dynamic'] or attr.startswith('__') or hasattr(object,attr):return None
  if len(info['bases'])>1:return None
  if info['bases'] and info['bases'][0]!='object':return lookup(info['bases'][0],attr,seen+(cls,))
  return 'absent'
 memo={}
 def resolve(n):
  if isinstance(n,ast.Name):return env.get(n.id)
  if not isinstance(n,ast.Call):return
  if n in memo:return memo[n]
  fn=n.func;sig=None;owner=None;bound=False;result=None
  if isinstance(fn,ast.Name) and fn.id in links:
   sym=links[fn.id]
   if classes.get(sym):
    result=sym;sig=lookup(sym,'__init__');bound=True
   else:sig=funcs.get(sym)
  elif isinstance(fn,ast.Attribute):
   owner=resolve(fn.value)
   if owner:sig=lookup(owner,fn.attr);bound=True
   elif isinstance(fn.value,ast.Name) and fn.value.id in links and classes.get(links[fn.value.id]):
    sig=lookup(links[fn.value.id],fn.attr)
    bound=isinstance(sig,dict) and 'classmethod' in sig['decor']
  state='?'
  if sig=='absent':state='absent'
  if isinstance(sig,dict):
   if not any(isinstance(x,ast.Starred) for x in n.args) and all(t.arg for t in n.keywords):
    state=bind(sig,len(n.args),[t.arg for t in n.keywords],bound)
   ret=sig['ret'].strip("'").split('[')[0]
   if ret in classes:result=ret
   if ret=='Self':result=owner
  if n in protected and state not in ('?','ok'):state='?'
  calls.append([ast.unparse(fn)[:90],state])
  memo[n]=result
  return result
 for s in case.body:
  for n in ast.walk(s):
   if isinstance(n,ast.Call):resolve(n)
  if isinstance(s,ast.Assign):
   for t in s.targets:
    if isinstance(t,ast.Name):env[t.id]=resolve(s.value)
 return calls or [['unresolved','?']]
def protocol(r,idx=None):
 if idx is None:return [sg(r,n) for n in r['ids']]
 memo={}
 for name in r['ids']:
  key=name.split('[',1)[0]
  if key not in memo:memo[key]=te(r,name,idx)
 return [memo[n.split('[',1)[0]] for n in r['ids']]
