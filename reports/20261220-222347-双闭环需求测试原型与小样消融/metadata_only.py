"""Public Python metadata only. Never invoke API behavior."""
import pkgutil,importlib,inspect,json,pydantic.experimental
d={}
for obj in pkgutil.iter_modules(pydantic.experimental.__path__):
 if obj.name.startswith('_'):continue
 name='pydantic.experimental.'+obj.name
 try:mod=importlib.import_module(name)
 except Exception:continue
 names=getattr(mod,'__all__',None) or [k for k in vars(mod) if not k.startswith('_')]
 entry={}
 for k in names:
  func=getattr(mod,k,None)
  if not callable(func):continue
  try:entry[k]=str(inspect.signature(func))[:350]
  except Exception:continue
  a=inspect.signature(func).return_annotation
  a=getattr(a,'__origin__',a)
  if isinstance(a,type):entry[k+' methods']=[m for m in dir(a) if not m.startswith('_')]
 d[name]=entry
print(json.dumps(d))
