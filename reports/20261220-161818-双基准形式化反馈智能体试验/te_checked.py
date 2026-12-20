"""Each call uses fresh arguments. TestExplora public signatures only."""
def run(task,a):
 if task=='0017':
  from pinject.bindings import default_get_arg_names_from_class_name as f
  x,y=a;assert f(x)==([y] if y else [])
 elif task=='0095':
  from tljh.config import parse_value
  x,y=a;v=parse_value(x)
  assert v==y and type(v)==type(y)
 elif task=='0254':
  from emoji.core import distinct_emoji_lis
  x,y=a;v=distinct_emoji_lis(x)
  assert isinstance(v,list) and len(v)==len(y) and set(v)==set(y)
 elif task=='0472':
  from bleach.html5lib_shim import convert_entities
  x,y=a;assert convert_entities(x)==y
 elif task=='0499':
  from funcy.colls import get_in
  x,p,d,y=a;v=get_in(x,p,default=d)
  assert v==y and type(v)==type(y)
 elif task=='1232':
  from more_itertools.more import chunked
  n,b,strict=a
  want_error=strict and (b is None or n%b!=0)
  vals=list(range(n))
  try:
   stream=chunked(vals,b,strict=True) if strict else chunked(vals,b)
   out=[]
   for chunk in stream:
    if strict and b is not None:assert len(chunk)==b
    out.append(chunk)
  except ValueError:
   assert want_error
  else:
   assert not want_error and out==[vals[i:i+b] for i in range(0,n,b)]
 elif task=='1233':
  from more_itertools.more import zip_equal
  n,m,g=a
  x,y=list(range(n)),list(range(10,10+m))
  try:out=list(zip_equal(x,iter(y) if g else y))
  except Exception as exc:
   if type(exc).__name__!='UnequalIterablesError':raise
   assert n!=m
  else:assert n==m and out==list(zip(x,y))
 elif task=='1397':
  import markdown.__meta__ as lib
  from inspect import signature
  from unittest.mock import patch
  n,stage,i,y=a
  args=(1,2,n,stage,i)
  if len(signature(lib._get_version).parameters):
   v=lib._get_version(args)
  else:
   with patch.object(lib,'version_info',args):
    v=lib._get_version()
  assert v==y
 else:raise KeyError(task)
