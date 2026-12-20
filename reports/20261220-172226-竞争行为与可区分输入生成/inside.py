"""Inside offline Docker only. Collect observed outcomes at the actual assertion line."""
import os,sys,json,ast,contextlib,tempfile,signal
from pathlib import Path
os.environ['PYTEST_DISABLE_PLUGIN_AUTOLOAD']='1'
os.environ['PYTHONDONTWRITEBYTECODE']='1'
import pytest
pool=json.load(sys.stdin)
raw={};markers={};links={}
def alarm(*args):raise TimeoutError()
signal.signal(signal.SIGALRM,alarm)
class Recorder:
 def pytest_runtest_setup(self,item):signal.alarm(12)
 def pytest_runtest_teardown(self,item):signal.alarm(0)
 def pytest_runtest_makereport(self,item,call):
  mod=Path(str(item.fspath)).name
  k,arm,names=links[mod]
  idx=names.index(item.name)
  if call.excinfo is None:
   if call.when=='call':raw[k][arm][idx]='pass'
   return
  err=call.excinfo.value
  tb=err.__traceback__
  while tb.tb_next:tb=tb.tb_next
  is_final=isinstance(err,AssertionError) and Path(tb.tb_frame.f_code.co_filename).name==mod and tb.tb_lineno in markers[mod]
  st='assert' if is_final else 'error/'+type(err).__name__
  if call.when!='call' or isinstance(err,(TimeoutError,pytest.skip.Exception,pytest.xfail.Exception)):st='unscored'
  raw[k][arm][idx]=st
with tempfile.TemporaryDirectory() as td:
 for no,(k,r) in enumerate(pool.items()):
  raw[k]={}
  for a,src in r.items():
   mod='test_group_'+str(no)+'_'+a+'.py'
   (Path(td)/mod).write_text(src)
   defs=[f for f in ast.parse(src).body if isinstance(f,ast.FunctionDef)]
   names=[f.name for f in defs if f.name.startswith('test_')]
   assert len(names)==(16 if a=='grid' else 3)
   links[mod]=(k,a,names)
   markers[mod]={f.body[-1].lineno for f in defs if isinstance(f.body[-1],ast.Assert)}
   raw[k][a]=['collection']*len(names)
 with open(os.devnull,'w') as d,contextlib.redirect_stdout(d),contextlib.redirect_stderr(d):
  code=pytest.main(['-q','--assert=plain','--noconftest','--continue-on-collection-errors','-p','no:cacheprovider','--tb=no','-c','/dev/null',td],plugins=[Recorder()])
  signal.alarm(0)
 assert code in [0,1,2,5],int(code)
print(json.dumps(raw),flush=True)
