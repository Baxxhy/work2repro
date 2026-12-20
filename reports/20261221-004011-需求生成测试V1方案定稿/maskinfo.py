from sgbase import *
import re,hashlib
def field(line,key):
 pat=re.search('"'+key+r'"\s*:\s*',line)
 if pat is None:return None
 return json.JSONDecoder().raw_decode(line,pat.end())[0]
def masks():
 gs={k.rsplit('_',1)[0] for k in read('suites.json')}
 found={}
 for l in open('../data/full_set.jsonl'):
  i=field(l,'instance_id')
  if i not in gs:continue
  patch=field(l,'mask_patch')
  if i in found:assert found[i]==patch
  found[i]=patch
 assert set(found)==gs
 return found
if __name__=='__main__':
 for i,p in masks().items():
  print(i,len(p),[l for l in p.splitlines() if l.startswith('+++ ')][:10],[l for l in p.splitlines() if l.startswith('+') and not l.startswith('+++')][:8])
