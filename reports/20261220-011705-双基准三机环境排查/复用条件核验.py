"""仅对镜像 ID 不同的 TDD 注册容器做 inspect，调用原项目的纯判断函数，不调用 resolve/start。"""
import ast,csv,json,os
from pathlib import Path
from typing import Any,Mapping
from collections import Counter
import docker
b=Path.home()/'Baxxhy/BugReproduce/brt6'
tree=ast.parse((b/'runtime/official_container_registry.py').read_text())
names={'_container_attrs','container_is_reusable','_is_official_name'}
body=[x for x in tree.body if isinstance(x,ast.FunctionDef) and x.name in names]
assert len(body)==3
exec(compile(ast.Module(body=body,type_ignores=[]),'registry','exec'),globals())
reg=json.loads((b/'.runtime/official_container_registry.json').read_text())['instances']
os.environ.pop('DOCKER_CONTEXT',None)
os.environ['DOCKER_HOST']='unix:///run/mutate-docker.sock'
client=docker.from_env(timeout=25)
assert client.info()['DockerRootDir']=='/root/lby-docker'
f=Path('本机容器复用核对.csv')
rows=list(csv.DictReader(f.open()))
prev={r['id']:r for r in csv.DictReader(open('TDD本机重评.csv'))}
class Observed:
    def __init__(self,attrs):self.attrs=attrs
    def reload(self):pass
for r in rows:
    r['same_tag']=r['would_pass']=r['pre_rebuild']=''
    if r['registry']!='TDD' or r['compare_tdd']!='different':continue
    iid=r['id']
    e=reg[iid]
    tag='sweb.eval.x86_64.'+iid+':latest'
    obj=client.api.inspect_container(e['container_name'])
    assert obj['Image']==r['container_image'] and obj['State']['Status']==r['container_state']
    r['same_tag']=int(obj['Config']['Image']==e['image']==tag)
    r['would_pass']=int(_is_official_name(e['container_name'],tag) and container_is_reusable(Observed(obj),tag))
    r['pre_rebuild']=int(obj['Created'][:19]<'2026-12-18T02:40:00')
print(Counter((r['same_tag'],r['would_pass'],r['pre_rebuild']) for r in rows))
print(Counter((r['id'].split('__')[0],r['would_pass']) for r in rows if prev[r['id']]['rebuild'] and prev[r['id']]['prior']!=prev[r['id']]['rebuild']))
with f.open('w') as target:
    w=csv.DictWriter(target,fieldnames=rows[0],lineterminator='\n')
    w.writeheader()
    w.writerows(rows)
