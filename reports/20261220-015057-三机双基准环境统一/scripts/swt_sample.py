import os,sys,uuid,json,csv
from pathlib import Path
host=sys.argv[1]
site={'local':'brt6','qmx':'brt6','4x3090':'brt6-latest'}[host]
base=Path.home()/'Baxxhy/BugReproduce'
root=base/site
vendor=root/'evaluation/vendor/swtbench'
from project_path import bind_project
bind_project(root)
sys.path[:0]=[str(vendor),str(vendor/'src')]
os.environ.update(BRT_SWT_LOCAL_REPOS=str(base/'swe_repos'),BRT_SWT_EVAL_ISOLATION='fresh')
from brt6.evaluation import swtbench_runtime_compat as compat
compat.install()
from src import run_evaluation as runner
from src.test_spec import make_test_spec
import docker
i='astropy__astropy-12907'
run_id='offline_'+uuid.uuid4().hex[:12]
work=Path('swt_samples').resolve()/run_id
work.mkdir(parents=True)
x=next(row for row in json.load(open(base/'brt6/data/official/swt276_official_eval.json')) if row['instance_id']==i)
x.update(golden_code_patch=x['patch'],golden_test_patch=x['test_patch'])
spec=make_test_spec(x)
e=spec.exec_spec
scope={'local':'Lite-local','qmx':'Lite-qmx','4x3090':'Lite-3090'}[host]
tag=next(r['tag'] for r in csv.DictReader(open('matrix.csv')) if r['scope']==scope and r['id']==i)
assert tag==e.instance_image_key,(tag,e.instance_image_key)
name=tag.split(':')[0]+'.audit.'+run_id
type(e).get_instance_container_name=lambda self:name
os.chdir(work)
client=docker.from_env(timeout=1200)
image=client.images.get(tag)
from docker.models.containers import ContainerCollection
create=ContainerCollection.create
def isolated(self,*a,**kw):
 kw['network_mode']='none'
 kw['labels']={'bench_check':'20261220-015057','audit_sample':run_id}
 return create(self,*a,**kw)
ContainerCollection.create=isolated
print('starting',host,run_id,flush=True)
try:
 runner.run_instance(spec,dict(instance_id=i,model_name_or_path='audit',model_patch=x['test_patch']),False,False,True,run_id,['vanilla'],timeout=900)
 paths=[]
 for key in ('pred_pre__audit','pred_post__audit','gold_pre','gold_post','base_pre','base_post'):
  items=list(work.glob('run_instance_swt_logs/**/'+key+'/**/test_output.txt'))
  assert len(items)==1,(key,len(items))
  paths+=items
 report=runner.report_results('audit',run_id,x['patch'],paths,i,x['repo'],'unit_test')
 (work/'result.json').write_text(json.dumps(report))
 print('done',report[i]['resolved'],flush=True)
finally:
 for c in client.containers.list(all=True,filters={'label':'audit_sample='+run_id}):
  if host=='qmx':assert c.status=='exited'
  elif c.attrs['Image']==image.id:c.remove(force=True)
