"""Post-evaluation only. Reproduce original correct-version errors without changing code."""
from sg_run import *
import re
selected=read('SG-suites.json')
source={i['instance_id']:i for i in map(json.loads,open('../data/full_set.jsonl'))}
trace=child.replace("states.append(['reject' if isinstance(e,AssertionError) else 'error',type(e).__name__,lines])","states.append([type(e).__name__,lines,type(e.__cause__).__name__ if e.__cause__ else None,str(e.__cause__)[:170] if e.__cause__ else None])")
for g in sorted({k.rsplit('_',1)[0] for k in selected}):
 rows=source[g];p={k:dict(n=r['n'],variants={'Original':r['variants']['Original']}) for k,r in selected.items() if k.rsplit('_',1)[0]==g}
 payload=dict(root='/root/my_repo',start=[rows['mask_patch'],rows['gold_patch']],variants={'gold':''},pool=p,child=trace)
 out=run(g,payload,wrapper)['gold']
 for k,v in out.items():
  for j,r in enumerate(v['Original'],1):
   if r[0]!='pass':
    r[-1]=re.sub(r'0x[0-9a-fA-F]+','<address>',r[-1]) if r[-1] else None
    print(json.dumps(dict(task=k,i=j,observation=r)),flush=True)
