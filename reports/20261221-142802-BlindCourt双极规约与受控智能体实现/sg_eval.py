"""Remote wrapper. Only the scoring call touches evaluation variants."""
from sgbase import *
item=json.load(sys.stdin);k=item['key'];i=k.rsplit('_',1)[0]
assert k in read('sgpublic.json')
mode=item['mode']
test=item['code']
if mode=='score':
 rows=[v for v in map(json.loads,open('../data/full_set.jsonl')) if v['instance_id']==i]
 assert len({(v['mask_patch'],v['gold_patch']) for v in rows})==1
 start=[rows[0]['mask_patch'],rows[0]['gold_patch']]
 versions={'gold':'',**{v['spec']['spec_id']:v['mutant_patch'] for v in rows}}
else:
 start=[next(v['mask_patch'] for v in map(json.loads,open('../data/full_set.jsonl')) if v['instance_id']==i)]
 versions={'masked':''}
child="""import sys,json,os,contextlib,traceback
sys.path[:0]=[os.getcwd()+'/src',os.getcwd()]
data=json.load(sys.stdin)
result=[]
def exc(e):
 return ['reject' if isinstance(e,AssertionError) else 'error',type(e).__name__]
with open(os.devnull,'w') as dev,contextlib.redirect_stdout(dev),contextlib.redirect_stderr(dev):
 try:
  import tempfile,importlib.util
  path=tempfile.mkdtemp()+'/certificate.py'
  with open(path,'w',encoding='utf8') as src:src.write(data['code'])
  spec=importlib.util.spec_from_file_location('certificate',path)
  mod=importlib.util.module_from_spec(spec)
  sys.modules['certificate']=mod
  spec.loader.exec_module(mod)
  m=vars(mod)
  assert callable(m['target']) and callable(m['check_case'])
  for case in m['build_cases']():
   if set(case)!={'args','kwargs'}:raise ValueError('case keys')
   try:m['check_case'](case)
   except BaseException as e:result.append(exc(e))
   else:result.append(['pass'])
   if len(result)>500: raise ValueError('too many cases')
  if not result:raise ValueError('empty')
 except BaseException as e:result=[['build_error',type(e).__name__,str(e)[:150]]]
print(json.dumps(result))"""
wrapper=init+"""
import os
if d['hatch']:os.chdir('/testbed')
assert sp.check_output(['git','rev-parse','HEAD'],text=True).strip().startswith(d['commit'])
def apply(p,undo=False):
 sp.run(['git','apply','--whitespace=nowarn']+(['-R'] if undo else [])+['-'],input=p,text=True,check=True,capture_output=True)
for patch in d['start']:apply(patch)
out={}
for name,patch in d['versions'].items():
 if patch:apply(patch)
 try:
  z=sp.run([sys.executable,'-B','-c',d['child']],input=json.dumps(d['item']),text=True,capture_output=True,timeout=120)
  out[name]=json.loads(z.stdout.strip().splitlines()[-1])
 except Exception as e:out[name]=[['runtime_error',type(e).__name__]]
 if patch:apply(patch,True)
print(json.dumps(out))
"""
p=dict(hatch=k.startswith('pypa__'),start=start,versions=versions,item=item,child=child if mode=='score' else P('witness.py').read_text())
print(json.dumps(run(i,p,wrapper)))
