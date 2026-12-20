"""Run the selected environment-only repairs. No test or production file edits."""
from engine4 import P,cf,save,evaluate,json,shutil,os,traceback
import hashlib,sys,time
root=P('lite517')
packages=P('/root/lby-docker/tex-repair/lite517')
fixes={'stats':'0087-000 0087-001','pillow':'0096-000 0096-001','plot':'0140-000','storage':'0261-000','html':'0471-000','java':'0532-000 0534-000 0535-000 0536-000','db':'0668-000','slug':'0707-000 0707-001 0707-002','arrow':'0751-003 0751-004','proc':'1002-000','nbqa':'1035-002 1035-004 1035-007 1037-000 1037-001 1037-002','agent':'1335-000'}
jobs={k:name for name,ks in fixes.items() for k in ks.split()}
data={v['task']:v for v in json.load(open(root/'saved.json'))}
def job(k):
 name=jobs[k]
 d=root/os.getenv('LITE_REPLAY','repaired')/k
 if (d/'score.json').is_file():return
 d.mkdir(parents=True,exist_ok=True)
 old=data[k]
 src=P(old['logs'])
 assert old['source']=='baseline'
 for f in ['meta.json','test_generated.py']:
  shutil.copyfile(src/f,d/f)
 assert hashlib.sha256((d/'test_generated.py').read_bytes()).hexdigest()==old['test_sha']
 mounts=json.load(open(src/'mounts.json')) if (src/'mounts.json').exists() else []
 cache=P('/root/lby-docker/testexplora-local-deps')/k
 if not mounts and cache.is_dir():mounts.append(str(cache))
 assert all(x.startswith('/root/lby-docker/') for x in mounts)
 options=['-e','OPENBLAS_NUM_THREADS=1','-e','OMP_NUM_THREADS=1','-e','MPLCONFIGDIR=/tmp/mpl']
 if name=='java':
  jdk=P('/root/java/jdk-17.0.20.1+1')
  assert (jdk/'bin/java').is_file()
  options+=['-v',str(jdk)+':/opt/jdk:ro','-e','PATH=/opt/jdk/bin:/usr/local/bin:/usr/bin:/bin']
  if k=='0535-000':(d/'compile.sh').write_text('true')
 else:
  extra=packages/name
  for attempt in range(120):
   if (extra/'.ready').exists():break
   time.sleep(5)
  if not (extra/'.ready').exists():
   print('pending',k,name,flush=True);return
  if name in ['stats','nbqa']:mounts.insert(0,str(extra))
  else:mounts.append(str(extra))
  if name=='storage':mounts.extend(['/root/lby-docker/tex-repair/83d75d26a4d63d3b','/root/lby-docker/tex-repair/common','/root/lby-docker/tex-repair/boot'])
  if name=='slug':mounts.extend([str(packages/'cookie'),'/root/lby-docker/tex-repair/5e3781ba3a3bb645','/root/lby-docker/tex-repair/common','/root/lby-docker/tex-repair/boot'])
  if name=='nbqa':options+=['-e','PATH=/deps0/bin:/usr/local/bin:/usr/bin:/bin']
 save(d/'mounts.json',mounts)
 save(d/'settings.json',dict(paths=[],options=options))
 score=evaluate(d)
 assert score['entry'] and score['base'].keys()==score['head'].keys()==old['score']['head'].keys()
 save(d/'score.json',score)
 print('done',k,[list(x['head'].values()).count('pass') for x in [old['score'],score]],flush=True)
with cf.ThreadPoolExecutor(3) as pool:
 todo={pool.submit(job,k):k for k in jobs if not sys.argv[1:] or jobs[k] in sys.argv[1:] or k in sys.argv[1:]}
 for task in cf.as_completed(todo):
  try:task.result()
  except Exception:print('ERROR',todo[task],traceback.format_exc(),flush=True)
