"""Inside an isolated offline container only. Reads code and function names, no labels."""
import json,sys,tempfile,os,subprocess as sp,types,contextlib,warnings,signal,xml.etree.ElementTree as ET
from pathlib import Path
def alarm(*_):raise TimeoutError()
def error(ex):
 return type(ex).__name__+('/'+str(ex.name)[:80] if isinstance(ex,ModuleNotFoundError) else '')
def probes(k,r):
 m=types.ModuleType('test_probe_'+k);sys.modules[m.__name__]=m;m.__file__=m.__name__+'.py'
 result=[]
 try:
  signal.signal(signal.SIGALRM,alarm);signal.alarm(20)
  exec(compile(r['probe'],m.__file__,'exec',dont_inherit=True),m.__dict__)
 except BaseException as ex:return ['collection/'+error(ex)]*3
 finally:signal.alarm(0)
 for n in r['names']:
  try:
   signal.alarm(15)
   vals=getattr(m,n)()
   result.append([int(bool(v)) for v in vals])
  except BaseException as ex:result.append('exception/'+error(ex))
  finally:signal.alarm(0)
 return result
def standalone(pool):
 with tempfile.TemporaryDirectory() as td:
  p=Path(td);xml=p/'result.xml';files={};result={}
  for i,(k,r) in enumerate(pool.items()):
   result[k]={}
   for a,src in r['suites'].items():
    fname='test_'+str(i)+'_'+a
    files[fname]=(k,a);(p/(fname+'.py')).write_text(src)
    result[k][a]=['collection']*3
  env=dict(os.environ,PYTEST_DISABLE_PLUGIN_AUTOLOAD='1',PYTHONDONTWRITEBYTECODE='1')
  job=sp.run([sys.executable,'-B','-m','pytest','-q','--noconftest','--continue-on-collection-errors','-p','no:cacheprovider','--tb=no','-c','/dev/null','--junitxml='+str(xml),td],env=env,stdout=sp.DEVNULL,stderr=sp.DEVNULL,timeout=180)
  if not xml.is_file():raise RuntimeError('pytest: '+str(job.returncode))
  for item in ET.parse(xml).iter('testcase'):
   mod=item.get('classname','').split('.')[-1]
   if mod not in files:continue
   k,a=files[mod];fn=item.get('name')
   if fn not in pool[k]['names']:continue
   st='failed' if item.find('failure') is not None else 'other' if any(item.find(v) is not None for v in ('skipped','error')) else 'pass'
   result[k][a][pool[k]['names'].index(fn)]=st
  return result
pool=json.load(sys.stdin)
raw=standalone(pool)
with open(os.devnull,'w') as dev,contextlib.redirect_stdout(dev),contextlib.redirect_stderr(dev),warnings.catch_warnings():
 warnings.simplefilter('ignore')
 for k,r in pool.items():raw[k]['obs']=probes(k,r)
print(json.dumps(raw),flush=True)
