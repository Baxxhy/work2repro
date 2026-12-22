from oracle import *
def changes(diff,side):
 dest={};file=None;left=right=None
 for line in diff.splitlines():
  if line.startswith('+++ '):
   file=line[4:].split('\t')[0].removeprefix('b/');dest.setdefault(file,set());left=right=None
  elif file and line.startswith('@@ '):
   match=re.search(r'@@ -(\d+)(?:,\d+)? \+(\d+)',line)
   if match:left,right=map(int,match.groups())
  elif file and left is not None:
   if line.startswith('-'):
    if side==0:dest[file].add(left)
    left+=1
   elif line.startswith('+'):
    if side==1:dest[file].add(right)
    right+=1
   elif line.startswith(' '):left+=1;right+=1
 return {f:sorted(s) for f,s in dest.items() if s}
trace="""
import sys,hashlib,os,atexit,json
locs=PATHS
visits=set();returns=[];count=0
def tracer(frame,event,arg):
 if event!='call':return
 fn=frame.f_code.co_filename
 file=next((f for f in locs if fn.endswith('/'+f)),None)
 if not file:return
 touched=False
 def at(frame,event,arg):
  nonlocal touched
  if event=='line' and frame.f_lineno in locs[file]:
   visits.add((file,frame.f_lineno));touched=True
  if event=='return' and touched:
   label=type(arg).__name__
   if type(arg) in (int,float,str,bool,bytes,type(None)):label+=':'+hashlib.sha256(repr(arg).encode()).hexdigest()[:12]
   if len(returns)<100:returns.append((frame.f_code.co_name,label))
  return at
 return at
sys.settrace(tracer)
"""
def observe(a,k):
 dest=Path('.trace',a,k+'.json')
 if dest.exists():return
 sg='__' in k;raw=scores(a,k)
 v=raw['results']['final'];r=cases(k,a,v)
 if not r['clean'] or r['hit']:return
 src=(directory(a,k)/'final.py').read_text()
 if sg:
  inst,bad=k.rsplit('_',1);rec=next(t for t in g.groups[inst] if t['spec']['spec_id']==bad)
  diff=rec['mutant_patch'];run=g.score_sg
  kw={'groups':{inst:[rec]}};key='checksrc';good='gold'
 else:
  diff=g.te.dataset[int(k.split('-')[0])]['code_patch'];run=g.score_te
  kw={};key='original';bad='base';good='head'
 both={}
 for side in (0,1):
  for f,s in changes(diff,side).items():both.setdefault(f,set()).update(s)
 script=trace.replace('PATHS',repr(both))
 orig=getattr(g,key)
 kw[key]=script+orig.replace('trace=hits','trace=hits,lines=sorted(visits),returns=returns')
 got=clone(run,**kw)(k,{'only':src})['only']
 z={}
 for tag,u in got.items():
  paths=changes(diff,int(tag==bad if sg else tag==good))
  z[tag]=dict(matrix_same=bool(u['tests'] and u['tests']==v[tag]['tests']),entry=bool(u.get('trace')),marked=sum(map(len,paths.values())),hit_lines=sum(n in paths.get(f,[]) for f,n in u.get('lines',[])),returns=u.get('returns',[]))
 save(dest,dict(good=good,bad=bad,details=z));print(a,k,z[good]['hit_lines'],z[bad]['hit_lines'],flush=True)
def summary():
 rows=[]
 for p in Path('.trace').glob('*/*.json'):
  a=p.parent.name;k=p.stem;d=read(p);t,u=[d['details'][d[x]] for x in ['good','bad']]
  rows.append(dict(**meta(k,a),stable=int(t['matrix_same'] and u['matrix_same']),ref_entry=int(t['entry']),other_entry=int(u['entry']),ref_marked=t['marked'],other_marked=u['marked'],ref_visited=t['hit_lines'],other_visited=u['hit_lines'],return_delta=int(bool(t['returns'] and u['returns'] and t['returns']!=u['returns']))))
 dump('observations',rows)
if __name__=='__main__':
 activate()
 with cf.ThreadPoolExecutor(5) as pool:
  fs=[pool.submit(observe,a,k) for a in arms for k in keys]
  for f in fs:f.result()
 summary()
