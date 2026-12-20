"""Diagnostic only. Trace edited lines during each call on gold and target, after scores freeze."""
import json,re
from pathlib import Path
def changed(p):
 file={};side={'old':{},'new':{}}
 for l in p.splitlines():
  if l.startswith('--- a/'):file['old']='/root/my_repo/'+l[6:]
  elif l.startswith('+++ b/'):file['new']='/root/my_repo/'+l[6:]
  elif l.startswith('@@ '):old,new=map(int,re.match(r'@@ -(\d+)(?:,\d+)? \+(\d+)',l).groups())
  elif l.startswith('-'):
   if l[1:].strip():side['old'].setdefault(file['old'],[]).append(old)
   old+=1
  elif l.startswith('+'):
   if l[1:].strip():side['new'].setdefault(file['new'],[]).append(new)
   new+=1
  elif l.startswith(' '):old+=1;new+=1
 return side
trace="""seen={}
def tracer(f,event,arg):
 fn=f.f_code.co_filename
 if not fn.startswith('/root/my_repo/pydantic/'):return None
 if event=='line':seen.setdefault(fn,set()).add(f.f_lineno)
 return tracer
class Recorder:
 def pytest_runtest_call(self,item):
  seen.clear()
  sys.settrace(tracer)
"""
inside=Path('inside.py').read_text().replace('class Recorder:',trace).replace("  if call.excinfo is None:",'''  if call.when=='call':
   sys.settrace(None)
   raw[k].setdefault('trace',{}).setdefault(arm,{})[idx]={fn:sorted(ls) for fn,ls in seen.items()}
  if call.excinfo is None:''')
source=Path('sg_runner.py').read_text().replace("Path('inside.py').read_text()","instrumented")
source=source.replace("variants=variants,pool=pool","variants={k:v for k,v in variants.items() if k=='gold' or part+'_'+k in pool},pool=pool")
source=source.replace("  print(json.dumps([part,state,res]),flush=True)",'''  for key,values in res.items():
   if state not in ('gold',key.split('_')[-1]):continue
   loc=changed(variants[key.split('_')[-1]])['old' if state=='gold' else 'new']
   trace=values.pop('trace',{})
   out={}
   for arm in ('grid','free'):
    out[arm]=[]
    for idx in range(len(values[arm])):
     lines=trace.get(arm,{}).get(str(idx),{})
     hit=any(set(lines.get(fn,[])).intersection(numbers) for fn,numbers in loc.items())
     near=any(any(abs(n-r)<=4 for n in lines.get(fn,[]) for r in numbers) for fn,numbers in loc.items())
     out[arm].append(2 if hit else 1 if near else 0)
   print(json.dumps([key,state,values,out]),flush=True)''')
exec(compile(source,'sg_runner.py','exec'),dict(instrumented=inside,changed=changed))
