from pathlib import Path as P
from collections import Counter
import json,hashlib,shutil,tempfile,os
import concurrent.futures as cf
x=json.loads(P('lite517/merged.json').read_text())
by_id={r['task']:r for r in x}
assert len(by_id)==len(x)==517
def ok(r):
 s=r.get('score') or {}
 return bool(s.get('base')) and s['base'].keys()==s['head'].keys()
archives={int(k.split('-')[0]) for k in by_id}
print('tasks',len(x),'repos',len({r['repo'] for r in x}),'PRs',len(archives),'nonempty_archives',sum((P('archives')/f'{i}.tar.gz').is_file() and (P('archives')/f'{i}.tar.gz').stat().st_size>0 for i in archives))
print('paired',sum(map(ok,x)),'task_metadata',sum((P('out')/k/'meta.json').exists() for k in by_id),'prompts',sum((P('out')/k/'prompt.txt').exists() for k in by_id))
print('unpaired',[(r['task'],r['repo']) for r in x if not ok(r)])
stats=Counter()
missing=[]
for r in x:
 if not ok(r):continue
 d=P(r['path']).parent
 stats['score_files']+=P(r['path']).exists()
 stats['meta_files']+=(d/'meta.json').exists()
 stats['test_hash_ok']+=any(p.is_file() and hashlib.sha256(p.read_bytes()).hexdigest()==r['test_sha'] for p in [d/'test_generated.py',P(r.get('logs') or 'out/'+r['task'])/'test_generated.py'])
 if (d/'mounts.json').exists():
  stats['mount_configs']+=1
  for v in json.loads((d/'mounts.json').read_text()):
   stats['mount_refs']+=1
   if not P(v).exists():missing.append(r['task'])
 if (d/'settings.json').exists():
  opts=json.loads((d/'settings.json').read_text())['options']
  for i,v in enumerate(opts):
   if v=='-v':
    stats['volume_refs']+=1
    if not P(opts[i+1].split(':')[0]).exists():missing.append(r['task'])
print(dict(stats),'missing_explicit_mounts',len(missing),sorted(set(missing)),flush=True)
from engine4 import evaluate
def replay(k):
 r=by_id[k];src=P(r['path']).parent
 with tempfile.TemporaryDirectory() as tmp:
  d=P(tmp)/k;d.mkdir()
  for f in ['meta.json','test_generated.py','settings.json','mounts.json','compile.sh','py310']:
   if (src/f).is_file():shutil.copyfile(src/f,d/f)
  assert hashlib.sha256((d/'test_generated.py').read_bytes()).hexdigest()==r['test_sha']
  if not (d/'mounts.json').exists():(d/'mounts.json').write_text('[]')
  try:
   s=evaluate(d)
   print(k,r['repo'],'cases',len(s['base']),len(s['head']),'same_results',all(s[v]==r['score'][v] for v in ['base','head']),flush=True)
  except Exception as e:print(k,'failed',type(e).__name__,str(e)[:100],flush=True)
with cf.ThreadPoolExecutor(3) as pool:
 list(pool.map(replay,['0001-000','0457-000','0535-000','0087-000']))

