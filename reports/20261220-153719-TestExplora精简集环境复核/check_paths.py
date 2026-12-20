from pathlib import Path as P
from collections import Counter
import json
stats=Counter()
missing=[]
for r in json.load(open('lite517/merged.json')):
 if not r.get('score'):continue
 d=P(r['path']).parent
 if not (d/'meta.json').is_file():
  d=P(r['logs'])
  stats['using_logs']+=1
 assert (d/'meta.json').is_file()
 stats['metadata']+=1
 if (d/'mounts.json').is_file():
  stats['mount_configs']+=1
  for v in json.loads((d/'mounts.json').read_text()):
   stats['mounts']+=1
   if not P(v).exists():missing.append(r['task'])
 if (d/'settings.json').is_file():
  opts=json.loads((d/'settings.json').read_text())['options']
  for i,v in enumerate(opts):
   if v=='-v':
    stats['volumes']+=1
    if not P(opts[i+1].split(':')[0]).exists():missing.append(r['task'])
print(dict(stats),'missing_paths',len(missing),sorted(set(missing)))
