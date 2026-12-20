from sgbase import *
child="""import sys,json,contextlib,os,inspect,traceback
d=json.load(sys.stdin);p=d['pool'];out={}
sys.path[:0]=[os.getcwd()+'/src',os.getcwd()]
def run(code,n):
 m={'__name__':'certificate'};states=[]
 exec(compile(code,'suite','exec'),m)
 file=os.path.realpath(inspect.getmodule(m['target']).__file__)
 assert file.startswith(os.getcwd()+'/'),file
 for case in m['build_cases']():
  try:m['check_case'](case)
  except BaseException as e:
   lines=[f.lineno for f in traceback.extract_tb(e.__traceback__) if f.filename=='suite']
   states.append(['reject' if isinstance(e,AssertionError) else 'error',type(e).__name__,lines])
  else:states.append(['pass'])
 assert len(states)==n
 return states
with open(os.devnull,'w') as dev,contextlib.redirect_stdout(dev),contextlib.redirect_stderr(dev):
 for k,r in p.items():
  cache={};out[k]={}
  for arm,code in r['variants'].items():
   if code not in cache:cache[code]=run(code,r['n'])
   out[k][arm]=cache[code]
print('SG_RESULT='+json.dumps(out))"""
wrapper=init+"""
import os
os.chdir(d['root'])
assert sp.check_output(['git','rev-parse','HEAD'],text=True).strip().startswith(d['commit'])
assert not sp.check_output(['git','status','-uno','--short'])
def apply(p,rev=False):
 sp.run(['git','apply','--whitespace=nowarn']+(['-R'] if rev else [])+['-'],input=p,text=True,check=True)
for p in d['start']:apply(p)
out={}
for label,p in d['variants'].items():
 if p:apply(p)
 result=sp.run([sys.executable,'-B','-c',d['child']],input=json.dumps(dict(pool=d['pool'])),capture_output=True,text=True,timeout=180)
 if result.returncode:raise RuntimeError(result.stderr[-390:])
 out[label]=json.loads(result.stdout.split('SG_RESULT=')[-1].splitlines()[0])
 if p:apply(p,True)
print(json.dumps(out))
"""
def main():
 selected=read(sys.argv[1]);meta={k:v for m in map(json.loads,open('元数据-12-21.jsonl')) for k,v in m.items()}
 groups=sorted(set(k.rsplit('_',1)[0] for k in selected))
 db={i:[] for i in groups}
 for r in map(json.loads,open('../data/full_set.jsonl')):
  if r['instance_id'] in db:db[r['instance_id']].append(r)
 def play(i):
  rows=db[i];v=rows[0];p={k:r for k,r in selected.items() if k.rsplit('_',1)[0]==i}
  assert len({(q['mask_patch'],q['gold_patch']) for q in rows})==1
  variants={'gold':'',**{z['spec']['spec_id']:z['mutant_patch'] for z in rows}}
  assert len(variants)==1+len(rows)
  roots={'/testbed' if meta[k]['path'].startswith('/testbed/') else '/root/my_repo' for k in p}
  assert len(roots)==1
  payload=dict(root=roots.pop(),start=[v['mask_patch'],v['gold_patch']],variants=variants,pool=p,child=child)
  out=run(i,payload,wrapper)
  print(json.dumps([i,out]),flush=True)
 with cf.ThreadPoolExecutor(3) as pool:list(pool.map(play,groups))
if __name__=='__main__':main()
