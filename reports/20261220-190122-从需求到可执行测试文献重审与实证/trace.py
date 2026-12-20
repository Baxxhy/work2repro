"""Post-evaluation reach diagnosis. Never used during generation."""
import json,re
from pathlib import Path
def changed(p):
 files={};side={'old':{},'new':{}}
 for l in p.splitlines():
  if l.startswith('--- a/'):files['old']='/root/my_repo/'+l[6:]
  elif l.startswith('+++ b/'):files['new']='/root/my_repo/'+l[6:]
  elif l.startswith('@@ '):old,new=map(int,re.match(r'@@ -(\d+)(?:,\d+)? \+(\d+)',l).groups())
  elif l.startswith('-'):
   if l[1:].strip():side['old'].setdefault(files['old'],[]).append(old)
   old+=1
  elif l.startswith('+'):
   if l[1:].strip():side['new'].setdefault(files['new'],[]).append(new)
   new+=1
  elif l.startswith(' '):old+=1;new+=1
 return side
trace="""
def observe_with_trace(func,i,lines):
 seen={}
 def tracer(f,event,arg):
  fn=f.f_code.co_filename
  if not fn.startswith('/root/my_repo/pydantic/'):return None
  if event=='line':seen.setdefault(fn,set()).add(f.f_lineno)
  return tracer
 try:
  sys.settrace(tracer)
  return invoke(func,i)
 finally:
  sys.settrace(None)
  lines.append({fn:sorted(ls) for fn,ls in seen.items()})
"""
inside=trace+Path('inside.py').read_text().replace('y=[];obs=[]','y=[];obs=[];lines=[]').replace('invoke(m.observe,i)','observe_with_trace(m.observe,i,lines)').replace('dict(observed=obs,','dict(observed=obs,lines=lines,')
source=Path('sg_runner.py').read_text().replace("Path('inside.py').read_text()","instrumented")
source=source.replace("  print(json.dumps([part,state,res]),flush=True)",'''  for key,values in res.items():
   if state not in ('gold',key.split('_')[-1]):continue
   loc=changed(variants[key.split('_')[-1]])['old' if state=='gold' else 'new']
   out={}
   for arm,r in values.items():
    out[arm]=[]
    for lines in r.pop('lines',[]):
     hit=any(set(lines.get(fn,[])).intersection(numbers) for fn,numbers in loc.items())
     near=any(any(abs(n-r)<=4 for n in lines.get(fn,[]) for r in numbers) for fn,numbers in loc.items())
     out[arm].append(2 if hit else 1 if near else 0)
   print(json.dumps([key,state,values,out]),flush=True)''')
exec(compile(source,'sg_runner.py','exec'),dict(instrumented=inside,changed=changed))
