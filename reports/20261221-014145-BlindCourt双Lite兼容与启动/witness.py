import os,sys,json,ast,contextlib
sys.path[:0]=[os.getcwd()+'/src',os.getcwd()]
d=json.load(sys.stdin);out={}
with open(os.devnull,'w') as dev,contextlib.redirect_stdout(dev),contextlib.redirect_stderr(dev):
 exec(d['instrument'],globals())
 for w in d['witnesses']:
  item=out[w['witness_id']]={}
  try:
   import tempfile,types
   path=tempfile.mkdtemp()+'/certificate.py'
   with open(path,'w',encoding='utf8') as src:src.write(d['code'])
   mod=sys.modules['certificate']=types.ModuleType('certificate')
   mod.__file__=path
   trace={};m=vars(mod)
   exec(transform(d['code'],w,trace),m)
   for j,case in enumerate(m['build_cases']()):
    trace.update(hits=0,unknown=False)
    try:m['check_case'](case);state='pass'
    except AssertionError:state='reject'
    except BaseException:state='error'
    if trace['hits']==1:item[str(j)]=state
  except BaseException as exc:item['blocked']=type(exc).__name__
print(json.dumps(out))
