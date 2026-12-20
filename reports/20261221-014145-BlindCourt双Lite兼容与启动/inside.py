"""Runs only inside the isolated project container."""
import os,sys,ast,json,tempfile,subprocess as sp
from pathlib import Path
child=r"""import sys,json,pytest,os,contextlib,tempfile,ast
from pathlib import Path
d=json.load(sys.stdin);code=d['code'];trace={};log=[];status={}
w=d.get('w')
def save(r):
 key=r.nodeid.partition('::')[2] or r.nodeid
 if r.failed:
  status[key]=['fail' if r.when=='call' else 'error',str(r.longrepr).strip().splitlines()[-1][:190]]
 elif r.when=='call' and key not in status:status[key]=['pass' if r.passed else 'skip']
 elif r.skipped:status[key]=['skip']
class Plugin:
 def pytest_runtest_setup(self,item):
  trace.clear();trace.update(hits=0,unknown=False)
 def pytest_collectreport(self,report):
  if report.failed:log.append(str(report.longrepr)[-380:])
 def pytest_runtest_logreport(self,report):
  if report.when=='call' and w:
   if not trace.get('hits') or trace.get('unknown'):return
  save(report)
with tempfile.TemporaryDirectory() as td,open(os.devnull,'w') as dev,contextlib.redirect_stdout(dev),contextlib.redirect_stderr(dev):
 path=Path(td)/'test_generated.py'
 for src in Path.cwd().iterdir():
  if src.name!="test_generated.py" and not src.name.startswith("."):(Path(td)/src.name).symlink_to(src)
 if w:
  import builtins
  exec(d['instrument'],globals())
  code=transform(code,w,trace)
 path.write_text(code)
 rc=pytest.main(['-q','-p','no:cacheprovider','-c','/dev/null','--noconftest','--tb=short',str(path)],plugins=[Plugin()])
print(json.dumps(dict(rc=int(rc),items=status,collection=log[:2])))"""
def run(d):
 try:
  p=sp.run([sys.executable,'-B','-c',child],input=json.dumps(d),text=True,timeout=100,capture_output=True)
  return json.loads(p.stdout.strip().splitlines()[-1])
 except Exception as e:return dict(rc=98,items={},collection=[str(e)[:100]])
out={}
for k,packet in json.load(sys.stdin).items():
 out[k]={}
 for name,d in packet.items():
  out[k][name]=run(d)
print(json.dumps(out))
