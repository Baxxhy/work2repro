from pathlib import Path
import json
from collections import Counter
D=Path(__file__).resolve().parent
def read(f):return json.loads(f.read_text())
counts=Counter();matches=Counter();ex=[];l=[];audit=[]
for r in read(D/'interim.json'):
 a=r['scores']['full']
 k=r['id']
 o=read(D/'.runs'/k/'full/frozen.json')
 locks=[n for n,h in o['states'].items() if h['label']=='Protected-F2P' and ('def '+n+'(') in o['code']]
 audit.append(dict(id=k,same=o['code']==o['draft'],locks=len(locks),matched=len(set(locks)&set(a['code'].get('f2p',[]))),added=sum(x[1] is None for x in o['edits'])))
 if r['dataset']=='SG':
  if a['draft']['strict'] and not a['code']['strict']:
   print('loss',k,[(x.get('case',{}).get('id'),x.get('reason')) for x in o['explore']],a['draft'],a['code'])
  continue
 for n,h in o['states'].items():
  if h['label']=='Protected-F2P':
   counts['locked']+=1
   if ('def '+n+'(') in o['code']:counts['delivered']+=1
   counts['hit']+=n in a['code'].get('f2p',[])
   counts[str(h['real'].get('internal'))]+=1
   if a['code']['clean']==False and 'def '+n+'(' in o['code'] and not a['code']['hit']:ex.append((k,r['repo'],n,str(h['real']['error'])[:110]))
  if n in a['code'].get('f2p',[]):matches[h['label']]+=1
 if a['accepted']:l.append((k,r['repo'],len(o['edits']),sum(x[1]==None for x in o['edits']),a['code']['hit']))
print(counts,matches,ex[:4]);print(sorted(l,key=lambda x:-x[2])[:4])
(D/'interim_audit.json').write_text(json.dumps(audit,indent=1)+'\n')
