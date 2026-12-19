import os,sys,uuid,json,docker
from pathlib import Path
host=sys.argv[1]
base=Path.home()/'Baxxhy/BugReproduce'
d=base/('brt6/Tait/vendor/TDD-Bench-Verified' if host=='local' else 'TDD-Bench-Verified')
sys.path.insert(0,str(d))
os.environ.update(BRT_BENCH_OFFLINE='1',HF_DATASETS_OFFLINE='1',HF_HUB_OFFLINE='1')
from tddbench.harness.bench_guard import bind
bind()
from tddbench.harness.run_evaluation import make_test_spec,run_instance
source=base/('brt6/Tait/data/tdd/official.json' if host=='local' else 'TDD-Bench-Verified/TDD_Bench.json')
x=next(r for r in json.load(open(source)) if r['instance_id']==sys.argv[2])
spec=make_test_spec(x)
run_id='offline_'+uuid.uuid4().hex[:12]
print('starting',run_id,flush=True)
work=Path('tdd_guard_samples').resolve()
work.mkdir(exist_ok=True)
os.chdir(work)
client=docker.from_env(timeout=1200)
image=client.images.get(spec.instance_image_key)
from docker.models.containers import ContainerCollection
create=ContainerCollection.create
def isolated(self,*a,**kw):
 kw['network_mode']='none'
 kw['labels']={'bench_check':'20261220-015057','audit_sample':run_id}
 return create(self,*a,**kw)
ContainerCollection.create=isolated
try:
 result=run_instance(spec,dict(instance_id=x['instance_id'],model_name_or_path='audit',model_patch=x['patch']),False,False,client,run_id,900)
 print('done',str(result)[:180],flush=True)
finally:
 for c in client.containers.list(all=True,filters={'label':'audit_sample='+run_id}):
  if c.attrs['Image']==image.id:c.remove(force=True)
