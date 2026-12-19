"""只读比对本机注册表、Docker 实际容器与镜像索引，输出限基准实例。"""
import csv,json,os,subprocess
from pathlib import Path
from collections import Counter
from datetime import datetime,timezone,timedelta
base=Path.home()/'Baxxhy/BugReproduce/brt6'
reg=json.loads((base/'.runtime/official_container_registry.json').read_text())['instances']
out=[]
tags={x['id']:x for x in csv.DictReader(open('三机逐任务镜像.csv')) if x['scope']=='TDD'}
rebuilt={x['id'] for x in csv.DictReader(open('TDD本机重评.csv')) if x['rebuild']}
host='unix:///run/mutate-docker.sock'
os.environ.pop('DOCKER_CONTEXT',None)
os.environ['DOCKER_HOST']=host
root=Path(subprocess.check_output(['docker','info','--format','{{.DockerRootDir}}'],timeout=35,text=True).strip())
assert root==Path('/root/lby-docker')
def current():
    d=json.loads((root/'image/overlay2/repositories.json').read_text())['Repositories']
    return {t:v for name,m in d.items() if name.startswith(('sweb.eval.','exec.eval.')) for t,v in m.items()}
before=current()
import docker
client=docker.from_env(timeout=65)
objects=client.api.containers(all=True,filters={'name':['sweb.eval.','exec.eval.']})
byname={n.lstrip('/'):x for x in objects for n in x['Names']}
images=current()
now=datetime.now(timezone(timedelta(hours=8))).isoformat(timespec='seconds')
for i,r in sorted(tags.items()):
    expected=r['tag']
    assert before[expected]==images[expected]
    e=reg.get(i,{})
    c=byname.get(e.get('container_name'))
    typ='none' if not e else 'SWT' if e['image'].startswith('exec.') else 'TDD'
    actual=c['ImageID'] if c else ''
    status='missing' if not c else 'match' if actual==images[expected] else 'different'
    out.append(dict(id=i,rebuilt=int(i in rebuilt),registry=typ,container_state=c['State'] if c else '',image_id=images[expected],container_image=actual,compare_tdd=status,sampled=now))
with open('本机容器复用核对.csv','w') as f:
    w=csv.DictWriter(f,fieldnames=out[0],lineterminator='\n')
    w.writeheader()
    w.writerows(out)
print(now,Counter((x['rebuilt'],x['registry'],x['compare_tdd']) for x in out))
print(Counter((x['id'].split('__')[0],x['container_state']) for x in out if x['registry']=='TDD' and x['compare_tdd']=='different'))
print('tag drift',sum(tags[x['id']]['local']!=x['image_id'] for x in out))
