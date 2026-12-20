import ast,sys,os,inspect,json,contextlib,re
payload=json.load(sys.stdin)
def clean(e):
 return re.sub('0x[0-9a-fA-F]+','<address>',str(e))[:190]
def shape(x):
 if x is None or type(x) in (int,str,float,bool):return x
 if isinstance(x,(list,tuple)):return [shape(y) for y in x[:6]]
 return '<'+type(x).__name__+'>'
def observe(code,intercept):
 m={'__name__':'certificate'}
 tree=ast.parse(code)
 out={'events':[],'calls':[],'phase':'bind','completed':False,'received':0}
 target=next(x.value for x in tree.body if isinstance(x,ast.Assign) and any(isinstance(a,ast.Name) and a.id=='target' for a in x.targets))
 out['candidate']=ast.unparse(target)
 class Stop(BaseException):pass
 def boundary(*a,**kw):
  out['calls'].append(dict(index=out['received'],phase=out['phase'],kind='absent_target_stop',args=[shape(x) for x in a],kwargs={k:shape(v) for k,v in kw.items()}))
  raise Stop
 def bind(obj,attr):
  src=inspect.getmodule(obj if isinstance(obj,type) else type(obj))
  if src and getattr(src,'__file__',None):
   path=os.path.realpath(src.__file__)
   assert path.startswith('/root/my_repo/'),path
   out['module']=path
  if hasattr(obj,attr):return getattr(obj,attr)
  out['missing']=attr
  return boundary
 def fail(e):
  chain=[]
  while e is not None:
   chain.append([type(e).__name__,clean(e)])
   e=e.__cause__
  out['events'].append(dict(phase=out['phase'],index=out['received'],chain=chain))
 if intercept and isinstance(target,ast.Attribute):
  node=ast.Call(func=ast.Name(id='__sentinel_bind',ctx=ast.Load()),args=[target.value,ast.Constant(target.attr)],keywords=[])
  for x in tree.body:
   if isinstance(x,ast.Assign) and x.value is target:x.value=ast.copy_location(node,target)
  m['__sentinel_bind']=bind
 try:
  exec(compile(ast.fix_missing_locations(tree),'suite','exec'),m)
  t=m['target']
  if t is not boundary:
   path=os.path.realpath(inspect.getmodule(t).__file__)
   assert path.startswith('/root/my_repo/'),path
   out['module']=path;out['signature']=str(inspect.signature(t))
  def trace(frame,event,arg):
   if event=='call' and t is not boundary and frame.f_code is getattr(t,'__code__',None):
    out['calls'].append(dict(index=out['received'],phase=out['phase'],kind='real_candidate_entry',args={k:shape(v) for k,v in frame.f_locals.items()}))
   return None
  out['phase']='build'
  sys.settrace(trace)
  for i,case in enumerate(m['build_cases'](),1):
   out['received']=i;out['phase']='check'
   try:m['check_case'](case)
   except Stop:pass
   except BaseException as e:fail(e)
   out['phase']='build'
  out['completed']=True
 except BaseException as e:fail(e)
 finally:sys.settrace(None)
 return out
with open(os.devnull,'w') as dev,contextlib.redirect_stdout(dev),contextlib.redirect_stderr(dev):
 results={k:observe(r['code'],payload['mode']) for k,r in payload['tasks'].items()}
print('BOUNDARY='+json.dumps(results))
