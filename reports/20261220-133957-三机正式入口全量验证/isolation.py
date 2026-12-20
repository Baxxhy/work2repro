"""Workspace sitecustomize for the official CLIs. No grading overrides."""
import os,sys,json,uuid,traceback
from pathlib import Path
def setup():
 import docker
 from docker.models.containers import ContainerCollection
 root=Path.home()/'Baxxhy/BugReproduce'
 doc=json.loads((root/'bench_preflight/bench_manifest.json').read_text())
 assert os.environ['DOCKER_HOST']==doc['docker_host']
 ds=os.environ['AUDIT_SET']
 run=os.environ['AUDIT_ID']
 assert ds in ('swt','tdd') and run.startswith('all725_')
 if ds=='swt':
  from project_path import bind_project
  bind_project(Path(os.environ['AUDIT_SITE']))
  from brt6.evaluation.swtbench_runtime_compat import install
  install()
  from src.exec_spec import ExecSpec
  # Each of the six fresh states must have a name unrelated to pre-existing containers.
  ExecSpec.get_instance_container_name=lambda self:'audit.'+run+'.'+uuid.uuid4().hex
 create=ContainerCollection.create
 allowed={v['tag']:v['image'] for v in doc['cases'][ds].values()}
 def fresh(self,image,*args,**kw):
  tag=image if isinstance(image,str) else image.id
  if tag not in allowed and tag not in allowed.values():raise RuntimeError('unregistered image '+str(tag))
  kw.update(network_mode='none',labels={'formal725':run})
  return create(self,image,*args,**kw)
 ContainerCollection.create=fresh
 Path('boot.ok').write_text(json.dumps({'run':run,'python':sys.executable,'dataset':ds}))
try:setup()
except BaseException:
 traceback.print_exc()
 os._exit(79)
