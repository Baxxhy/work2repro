"""读取随报告保存的镜像清单。仅盘点指定服务，不创建、启动、构建、拉取或删除。"""
import argparse,csv,json,os,subprocess,sys
from pathlib import Path
from collections import Counter
def compare(rows,live,host):
    missing,drift,no_ref=[],[],[]
    for r in rows:
        tag=r['tag']
        if tag not in live:missing.append(r['id'])
        elif not r[host]:no_ref.append(r['id'])
        elif live[tag]!=r[host]:drift.append(r['id'])
    return missing,drift,no_ref
def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('host',choices=['local','qmx','4x3090'])
    p.add_argument('scope',choices=['TDD','Lite-local','Lite-qmx','Lite-3090','Verified-3090'])
    p.add_argument('--index',action='store_true',help='确认专用服务根目录后，仅核对 overlay2 磁盘索引')
    a=p.parse_args()
    rows=[x for x in csv.DictReader(Path(__file__).with_name('三机逐任务镜像.csv').open()) if x['scope']==a.scope]
    assert len(rows)=={'TDD':449,'Verified-3090':433}.get(a.scope,276)
    # QMX rootless 仅供核对现有实验，不用于新增持久化。
    path=Path('/run/user/%s/docker.sock'%os.getuid()) if a.host=='qmx' else Path('/run/mutate-docker.sock')
    if not path.is_socket():
        sys.exit('阻断：指定服务没有 socket，不回退到默认服务。')
    env=os.environ.copy()
    env.pop('DOCKER_CONTEXT',None)
    env['DOCKER_HOST']='unix://'+str(path)
    def docker(*args):
        try:
            return subprocess.check_output(['docker',*args],env=env,timeout=30 if args[0]=='info' else 120,text=True).strip()
        except subprocess.TimeoutExpired:
            sys.exit('Docker 查询超时，无法判断是否缺镜像。')
        except (subprocess.CalledProcessError,OSError):
            sys.exit('Docker 查询失败，无法判断是否缺镜像。')
    expected=Path.home()/'.local/share/docker' if a.host=='qmx' else Path('/root/lby-docker')
    if docker('info','--format','{{.DockerRootDir}}')!=str(expected):sys.exit('阻断：数据目录与报告不一致。')
    prefix='sweb' if a.scope=='TDD' else 'exec'
    if a.index:
        try:
            repos=json.loads((expected/'image/overlay2/repositories.json').read_text())['Repositories']
        except (OSError,ValueError,KeyError):
            sys.exit('不能读取本服务的 overlay2 索引。')
        live={t:v for r,m in repos.items() if r.startswith(prefix+'.eval.x86_64.') for t,v in m.items()}
        print('仅核对磁盘索引，不证明 Docker 可加载镜像。')
    else:
        tags=docker('image','ls','--filter','reference='+prefix+'.eval.x86_64.*:latest','--no-trunc','--format','{{.Repository}}:{{.Tag}} {{.ID}}')
        live=dict(line.split() for line in tags.splitlines())
    groups=compare(rows,live,a.host)
    print(a.scope,'清单任务数',len(rows))
    for label,x in zip(['缺少标签','镜像 ID 已变','无该机历史 ID'],groups):
        print(label,len(x),dict(Counter(i.split('__')[0] for i in x)),x[:5])
    if any(groups):return 2
    print('标签和本机历史 ID 一致。尚需验证运行入口、提交、离线依赖及双端测试。')
    return 0
if __name__=='__main__':sys.exit(main())
