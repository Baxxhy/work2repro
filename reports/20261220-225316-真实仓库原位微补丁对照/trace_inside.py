"""Offline worker. Run one pytest item per case and report setup/execution errors separately."""
import os,contextlib,sys,json,tempfile,pytest
from pathlib import Path
pool=json.load(sys.stdin)
def run():
 out={k:{a:{} for a in arms} for k,arms in pool.items()}
 lookup={}
 class Record:
  def pytest_runtest_logreport(self,report):
   name=report.nodeid.split('::')[-1]
   if name not in lookup:return
   k,a,i=lookup[name]
   if report.failed or report.skipped:out[k][a][i]='error'
   elif report.when=='call':out[k][a][i]='pass'
  @pytest.hookimpl(hookwrapper=True)
  def pytest_runtest_makereport(self,item,call):
   rep=(yield).get_result()
   if item.name not in lookup or call.when!='call':return
   k,a,i=lookup[item.name]
   if call.excinfo:
    e=call.excinfo.value
    tag='reject' if isinstance(e,AssertionError) and str(e)=='observation rejected' else 'error:'+type(e).__name__+' '+str(e)[:160]+' '+str(call.excinfo.traceback[-1].path).split('/')[ -1 ]+'#'+str(call.excinfo.traceback[-1].lineno+1)
    details[(k,a,i)]=tag
  def pytest_collectreport(self,report):
   if report.failed:
    file=report.nodeid.split('/')[-1]
    errors[file]=str(report.longrepr).strip().splitlines()[-1][:120]
 details={};errors={};files={}
 with tempfile.TemporaryDirectory() as td:
  for k,arms in pool.items():
   for a,p in arms.items():
    if not p['cases']:continue
    name='test_generated_'+str(len(files))
    file=Path(td)/(name+'.py');files[file.name]=(k,a)
    for i in p['cases']:
     out[k][a][i]='error:collection'
     lookup['test_'+name+'_'+i]=(k,a,i)
    file.write_text(p['code'].replace('def test_scenario_',f'def test_{name}_'))
  if files:
   rc=pytest.main(['-c','/dev/null','--assert=plain','--noconftest','--continue-on-collection-errors','-p','no:cacheprovider','--tb=no','-q',td],plugins=[Record()])
   if int(rc) not in (0,1,5):raise RuntimeError(int(rc))
 for (k,a,i),v in details.items():out[k][a][i]=v
 for file,msg in errors.items():
  if file in files:
   k,a=files[file]
   for i in out[k][a]:out[k][a][i]='error:collection:'+msg
 return out
os.environ['PYTEST_DISABLE_PLUGIN_AUTOLOAD']='1'
with open(os.devnull,'w') as dev,contextlib.redirect_stdout(dev),contextlib.redirect_stderr(dev):res=run()
print(json.dumps(res))
