"""Verify the final dependency probes separately from the main 725 cases."""
from pathlib import Path
import json,sys,hashlib
from audit_pairs import assess,load,home
h=sys.argv[1]
rows={}
for ds,file in [('swt','brt6/data/official/swt276_official_eval.json'),('tdd','brt6/Tait/data/tdd/official.json' if h=='local' else 'TDD-Bench-Verified/TDD_Bench.json')]:
 for x in load(home/file):rows[ds+'_'+x['instance_id']]=x
out={}
for d in ['deployed','retest']:
 for p in Path(d).glob('*.json'):
  case=load(p)
  r=assess(p,rows[p.stem])
  out[p.stem]=dict(status=r['status'],sha=r['sha'],id=r['image'],deps=case.get('dependencies',{}).get('status'),matched=r['matched'],trial=d)
assert len(out)==12,len(out)
for k,x in out.items():
 assert x['status']=='target_transition',(k,x['status'])
print(h,len(out),'ok')
Path('evidence',h).mkdir(exist_ok=True,parents=True)
Path('evidence',h,'deployment.json').write_text(json.dumps(out,sort_keys=True,indent=1))
