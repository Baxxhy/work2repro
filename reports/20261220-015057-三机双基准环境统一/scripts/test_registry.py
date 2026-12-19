import importlib.util,sys, tempfile, json
from pathlib import Path
from types import SimpleNamespace as NS
root=Path.home()/'Baxxhy/BugReproduce'
for p in [root/d/'runtime/official_container_registry.py' for d in ('brt6','brt6-latest','brt6_tdd_runtime/brt6','rq4_top3_flex_123_20261217/brt6','tait_tdd_ablation_20261217/brt6')]:
 if not p.exists():continue
 spec=importlib.util.spec_from_file_location('registry',p)
 m=importlib.util.module_from_spec(spec);sys.modules['registry']=m;spec.loader.exec_module(m)
 i='pytest-dev__pytest-10051';tag='sweb.eval.x86_64.'+i+':latest';name='sweb.eval.'+i+'.brt6persist'
 def obj(image,n=name):
  return NS(name=n,attrs={'Config':{'Image':tag},'Image':image,'State':{'Status':'exited'}},reload=lambda:None)
 for old,registered in [(True,True),(False,True),(True,False),(False,False)]:
  with tempfile.TemporaryDirectory() as tmp:
   r=m.OfficialContainerRegistry(Path(tmp)/'reg.json')
   if registered:r.confirm(instance_id=i,expected_image=tag,container_name=name)
   a=obj('old' if old else 'new')
   c=NS(images=NS(get=lambda tag:NS(id='new')),containers=NS(get=lambda name:a,list=lambda **kw:[a,obj('new',name+'.other')]))
   ret=r.resolve(c,instance_id=i,expected_image=tag,preferred_name=name)
   assert (ret.container is a)==(not old) and (ret.name==name)==(not old)
   r.confirm(instance_id=i,expected_image=tag,container_name=ret.name)
 print(p.relative_to(root),'4/4')
