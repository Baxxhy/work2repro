from engine4 import evaluate,save,P,shutil,cf,json,sys
from collections import Counter
import hashlib
x={r['task']:r for r in json.load(open('lite517/merged.json'))}
def run(k):
 d=P(sys.argv[1])/k; d.mkdir(exist_ok=True,parents=True)
 for f in ['meta.json','test_generated.py']:shutil.copyfile(P('out')/k/f,d/f)
 assert hashlib.sha256((d/'test_generated.py').read_bytes()).hexdigest()==x[k]['test_sha']
 (d/'py310').touch()
 save(d/'mounts.json',['/root/lby-docker/testexplora-local-deps/'+k,'/root/lby-docker/tex-repair/site310'])
 s=evaluate(d)
 old=x[k]['score']
 assert old['head'].keys()==s['head'].keys()==s['base'].keys()
 save(d/'score.json',s)
 for side in ['head','base']:
  z=(d/(side+'.log')).read_text()
  assert "has no attribute 'getargspec'" not in z
  print(k,side,dict(Counter(old[side][a]+'->'+v for a,v in s[side].items())),flush=True)
with cf.ThreadPoolExecutor(4) as p:
 list(p.map(run,['0774-000','0774-001','0777-000','0777-001']))

