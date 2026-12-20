from sgbase import *
child="""import sys,os,json,contextlib,signal
def timeout(*a):raise TimeoutError
signal.signal(signal.SIGALRM,timeout)
def run(v,subset):
 sys.path[:0]=['/testbed/src','/testbed/backend/src','/testbed'];m={'__name__':'certificate'};results={};ids=v['ids']
 try:
  signal.alarm(70)
  exec(compile(v['code'],'suite','exec'),m)
  import inspect
  module=inspect.getmodule(m.get('target'))
  if module and hasattr(module,'__file__') and module.__file__ and not os.path.realpath(module.__file__).startswith('/testbed/'):raise RuntimeError('external target')
  count=0
  for j,case in enumerate(m['build_cases'](),1):
   count=j
   if j not in subset:continue
   try:m['check_case'](case)
   except AssertionError:results[j]='reject'
   except BaseException as e:results[j]='error:'+type(e).__name__
   else:results[j]='pass'
  if count!=len(ids):raise ValueError('number of cases changed')
 except BaseException as e:
  return {i:'build:'+type(e).__name__ for i in subset}
 finally:signal.alarm(0)
 return results
p=json.load(sys.stdin);out={}
with open(os.devnull,'w') as dev,contextlib.redirect_stdout(dev),contextlib.redirect_stderr(dev):
 for k,v in p.items():
  out[k]={}
  for label,ids in v['sets'].items():
   out[k][label]=run(v,ids)
print('RESULT_1220='+json.dumps(out))"""
wrapper=init+"""
import os
os.chdir('/testbed')
assert sp.check_output(['git','rev-parse','HEAD'],text=True).strip().startswith(d['commit'])
assert not sp.check_output(['git','status','-uno','--short'])
def apply(p,rev=False):
 sp.run(['git','apply','--whitespace=nowarn']+(['-R'] if rev else [])+['-'],input=p,text=True,check=True)
for p in d['start']:apply(p)
out={}
for label,p in d['variants'].items():
 if p:apply(p)
 result=sp.run([sys.executable,'-B','-c',d['child']],input=json.dumps(d['pool']),capture_output=True,text=True,timeout=330)
 if result.returncode:raise RuntimeError(result.stderr[-310:])
 out[label]=json.loads(result.stdout.split('RESULT_1220=')[-1].splitlines()[0])
 if p:apply(p,True)
print(json.dumps(out))
"""
def main():
 selected=read(sys.argv[1])
 groups=set(k.rsplit('_',1)[0] for k in selected)
 db={i:[] for i in groups}
 for r in map(json.loads,open('../data/full_set.jsonl')):
  if r['instance_id'] in db:db[r['instance_id']].append(r)
 def play(i):
  rows=db[i];v=rows[0];p={k:r for k,r in selected.items() if k.rsplit('_',1)[0]==i}
  assert len({(q['mask_patch'],q['gold_patch']) for q in rows})==1
  variants={'gold':'',**{z['spec']['spec_id']:z['mutant_patch'] for z in rows}}
  payload=dict(start=[v['mask_patch'],v['gold_patch']],variants=variants,pool=p,child=child)
  out=run(i,payload,wrapper)
  print(json.dumps([i,out]),flush=True)
 with cf.ThreadPoolExecutor(3) as pool:list(pool.map(play,sorted(groups)))
if __name__=='__main__':main()
