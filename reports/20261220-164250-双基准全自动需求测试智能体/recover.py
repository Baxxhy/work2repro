"""One extra automatic format-only pass for exhausted stages, sensitivity set only."""
from agent import *
import shutil
from audit import action
d=Path('.work')
for r in map(json.loads,open('.inputs')):
 k=r['key'];f=d/k
 for a in ['draft','review','contract','self']:
  retry=f/(a+'.retry');saved=f/(a+'.exhausted')
  if (f/(a+'.json')).exists() or saved.exists() or not retry.exists():continue
  if len(json.load(open(retry))['history'])<3:continue
  shutil.copyfile(retry,saved)
  print('recovery',k,a,flush=True)
  if a in ('draft','review'):first(d,r)
  else:action(r,a,d)
