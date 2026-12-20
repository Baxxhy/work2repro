from select_lite import *
import hashlib,re,concurrent.futures as cf,ast
dest=P('lite517'); dest.mkdir(exist_ok=True)
def read(p):return json.loads(P(p).read_bytes())
def digest(p):return hashlib.sha256(P(p).read_bytes()).hexdigest()
base=read('fix4/live/outcomes.json')['tasks']
retry=read('fix4/live/all-retries.json')['tasks']
previous={r['task']:r for r in csv.DictReader(open(sys.argv[2]))}
def run(row):
 k,v,r,p,t=row
 orig=P('out')/k
 meta=read(orig/'meta.json')
 assert meta['task']==t and meta['model']=='gpt-6-luna'
 a=previous[k]
 obj=dict(task=k,split=v,repo=r,pr=p,name=t,source=a['status'],no_docs=meta['no_docs'],missing=len(meta['missing']),original_sha=digest(orig/'test_generated.py'))
 if a['status']=='other':return obj
 o=base[k] if a['status']=='baseline' else retry[k]
 path=P(o['score'])
 assert digest(path)==a['score_sha256']
 s=read(path)
 assert s['pr']==int(k[:4]) and s['base'].keys()==s['head'].keys()
 folders=['runtime','verified','entry-only']
 for f in folders:
  new=P('fix4/coverage')/f/k/'score.json'
  if (f=='runtime' or not(s['entry'] or s['change'])) and new.exists():
   assert all(read(new)[key]==s[key] for key in ('pr','base','head'))
   s=read(new);path=new;break
 d=P(o['score']).parent
 if not (d/'head.log').exists():
  ds=[x.parent for x in d.rglob('score.json') if (x.parent/'head.log').exists() and read(x)==read(o['score'])]
  if not ds:print('missinglog',k,path,flush=True)
  else:d=ds[0]
 h=digest(d/'test_generated.py') if (d/'test_generated.py').exists() else None
 if h!=(obj['original_sha'] if a['status']=='baseline' else o['sha256']):
  assert a['status']=='baseline' and any((d/'test_generated.py').read_bytes() in x.read_bytes() for x in orig.glob('answer*.txt'))
 assert s['entry'],k
 obj.update(score=s,path=str(path),sha=digest(path),test_sha=h,logs=str(d))
 for side in ('head','base'):
  log=(d/(side+'.log')).read_text(errors='replace')
  err=[l for l in log.splitlines() if re.search('^E +.*(FileNotFoundError|ModuleNotFoundError|ImportError|PermissionError|Read-only file system|Network is unreachable|ConnectionError|No module named|fixture .* not found|OSError|PackageNotFoundError)',l)]
  obj[side+'_env']=err[:4]
  m=re.findall(r'\b(\d+) (errors?|passed|failed|skipped|xfailed|xpassed|deselected)\b',log[-1200:])
  obj[side+'_counts']={b:int(a) for a,b in m}
 return obj
with cf.ThreadPoolExecutor(12) as pool:
 rows=list(pool.map(run,select(sys.argv[1])))
(dest/'saved.json').write_text(json.dumps(rows))
for a in rows:
 if 'score' not in a:continue
 if a['head_env'] or a['base_env'] or a['head_counts'].get('error') or a['head_counts'].get('errors'):
  print(a['task'],a['repo'],a['head_counts'],str(a['head_env'] or a['base_env'])[:120])
print('done',len(rows))
