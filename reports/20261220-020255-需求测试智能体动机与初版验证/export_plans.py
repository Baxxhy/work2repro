from pathlib import Path
import hashlib,json,csv,sys
from plan import verify
w=csv.writer(sys.stdout,lineterminator='\n')
w.writerow(['arm','spec','step','cases','complete','recorded','rechecked','sha256'])
for path in sorted(Path('..').glob('reqformal-1220-020255-*/decisions/*/audit.json')):
 arm=path.parents[2].name.split('-')[-1]
 sid=path.parent.name.split('_')[-1]
 for i,x in enumerate(json.loads(path.read_text()),1):
  p=x.get('plan',{})
  cs=p.get('cases',[])
  w.writerow([arm,sid,i,len(cs),sum(bool(c.get('allowed') and c.get('forbidden')) for c in cs),str(x.get('issues',x.get('error'))),str(verify(p)),hashlib.sha256(json.dumps(p,sort_keys=True).encode()).hexdigest()])
