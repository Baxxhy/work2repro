from pathlib import Path
import os,sys,json,csv,collections
root=Path.home()/'Baxxhy/BugReproduce'
site=root/sys.argv[2]
sys.path[:0]=[str(site.parent),str(site/'evaluation/vendor/swtbench'),str(site/'evaluation/vendor/swtbench/src')]
from project_path import bind_project
bind_project(site)
from brt6.evaluation import swtbench_runtime_compat as compat
os.environ['BRT_SWT_LOCAL_REPOS']=str(root/'swe_repos')
compat.install()
from src.exec_spec import make_exec_spec
scope={'qmx':'Lite-qmx','local':'Lite-local','4x3090':'Lite-3090'}[sys.argv[1]]
tags={r['id']:r['tag'] for r in csv.DictReader(open('matrix.csv')) if r['scope']==scope}
reg=site/'.runtime/official_container_registry.json'
old=json.load(open(reg))['instances'] if reg.exists() else {}
diff={};errors={}
for x in json.load(open(root/'brt6/data/official/swt276_official_eval.json')):
 i=x['instance_id']
 spec={k:x.get(k) for k in ['repo','version','instance_id','base_commit','environment_setup_commit']}
 spec['environment_setup_commit']=spec['environment_setup_commit'] or spec['base_commit']
 spec['golden_code_patch']=x['patch']
 try:
  key=make_exec_spec(spec).instance_image_key
  if key!=tags[i]:diff[i]=key
 except Exception as e:errors[i]=repr(e)[:200]
print(site.name,len(tags),len(diff),len(errors),collections.Counter(old[i]['image'].split('.')[0] for i in tags if i in old and old[i]['image']!=tags[i]),str(list(errors.items())[:1]),flush=True)
Path('score-recipe-'+sys.argv[2].replace('/','_')+'.json').write_text(json.dumps(dict(diff=diff,errors=errors)))
