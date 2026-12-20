import subprocess,sys,json,tempfile,os
from pathlib import Path
data=json.load(sys.stdin)
child="""import pytest,sys,json,io,contextlib,os
test,ids,pick=json.load(sys.stdin)
out={}
class Filter:
 def pytest_collection_modifyitems(self,items):
  def key(x):return '::'+x.nodeid.split('::',1)[-1]
  mapping={key(x):x for x in items}
  items[:]=[mapping[ids[i-1]] for i in pick if ids[i-1] in mapping]
 def pytest_runtest_logreport(self,report):
  k='::'+report.nodeid.split('::',1)[-1]
  if report.when=='call':out[k]='pass' if report.passed else 'fail' if report.failed else 'skip'
  elif report.failed:out[k]='error'
with open(os.devnull,'w') as dev,contextlib.redirect_stdout(dev),contextlib.redirect_stderr(dev):
 rc=pytest.main(['--noconftest','-c','/dev/null','-p','no:cacheprovider','--tb=no','-q',test],plugins=[Filter()])
print(json.dumps([int(rc),[out.get(ids[i-1],'missing') for i in pick]]))"""
res={}
for k,v in data.items():
 with tempfile.TemporaryDirectory() as td:
  f=Path(td)/'_tex_test.py';cache={}
  for name,code in v['variants'].items():
   selection=list(range(1,len(v['ids'])+1));f.write_text(code)
   key=code
   if key not in cache:
    try:
     p=subprocess.run([sys.executable,'-B','-c',child],input=json.dumps([str(f),v['ids'],selection]),capture_output=True,text=True,timeout=100)
     cache[key]=json.loads(p.stdout.strip().splitlines()[-1])
    except Exception as e:cache[key]=[type(e).__name__,[]]
   res.setdefault(k,{})[name]=cache[key]
print(json.dumps(res))
