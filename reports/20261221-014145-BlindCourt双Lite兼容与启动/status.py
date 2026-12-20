"""Read-only snapshot of the live queue, with distinct execution vs semantic results."""
from pathlib import Path as P
import json,sys,collections
base=P(__file__).resolve().parent
def read(p):return json.loads(p.read_text())
q=read(base/'queue.json')
for sg in (True,False):
 keys=[k for k in q if ('__' in k)==sg];st=collections.Counter();n=0
 for k in keys:
  f=base/'.work'/k;done=f/'done.json'
  if done.exists():
   d=read(done);st['completed']+=1;n+=d['cases']
   if '--detail' in sys.argv:print(k,d['completed'],d['cases'])
  elif (f/'history_error.json').exists():st['pending_retry']+=1
  elif f.exists():st['started']+=1
  else:st['waiting']+=1
 print('SG' if sg else 'TE',len(keys),dict(st),'cases',n)
