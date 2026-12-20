import pytest,os,contextlib,sys,json,tempfile
from pathlib import Path
os.environ['PYTEST_DISABLE_PLUGIN_AUTOLOAD']='1'
pool=json.load(sys.stdin)
results={k:{p:0 for p in tests} for k,tests in pool.items()}
names={}
class Recorder:
 def pytest_runtest_logreport(self,report):
  if report.when=='call':
   k,p=names[Path(report.nodeid.split('::')[0]).name]
   results[k][p]=int(report.passed)
  elif report.when=='teardown' and report.failed:
   k,p=names[Path(report.nodeid.split('::')[0]).name]
   results[k][p]=0
with tempfile.TemporaryDirectory() as td:
 for k,tests in pool.items():
  for p,src in tests.items():
   name='test_replay_%04d.py'%len(names)
   names[name]=(k,p)
   Path(td,name).write_text(src)
 with open(os.devnull,'w') as dev,contextlib.redirect_stdout(dev),contextlib.redirect_stderr(dev):
  status=pytest.main(['--assert=plain','--noconftest','--continue-on-collection-errors','-q','-c','/dev/null','-p','no:cacheprovider','--tb=no',td],plugins=[Recorder()])
  assert int(status) in (0,1)
print(json.dumps(results))
