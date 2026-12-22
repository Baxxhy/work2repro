"""Offline TestExplora pair replay, separate from generation."""
import concurrent.futures as futures
import hashlib,json,os,subprocess,tarfile,tempfile
from pathlib import Path
from model import save

IMAGE='testexplora-runtime:py311'
CONTAINER=r"""
import json,sys,pytest,os
sys.path[:0]=['/workspace','/workspace/src','/deps']+os.environ['LIBRARIES'].split(':')
class Recorder:
    def __init__(self):
        self.tests={}
        self.trace={}
        self.errors=[]
    def pytest_runtest_teardown(self,item):
        self.trace.update(getattr(item.module,'_TRACE',{}))

    def pytest_runtest_logreport(self,report):
        if report.when=='call' or report.failed or report.skipped:
            state=report.outcome if report.when=='call' else 'error'
            self.tests[report.nodeid.split('::')[-1]]=state
            if report.failed:self.errors.append(str(report.longrepr).splitlines()[-1][:150])
    def pytest_collectreport(self,report):
        if report.failed:self.errors.append(str(report.longrepr).splitlines()[-1][:150])
rec=Recorder()
rc=pytest.main(['-q','-p','no:cacheprovider','--disable-warnings','-c','/dev/null','/tmp/test_delivery.py'],plugins=[rec])
print('RESULTS='+json.dumps(dict(tests=rec.tests,trace=rec.trace,errors=rec.errors,rc=int(rc))))
"""

def commands(k,base):
    n=int(k.split('-')[0])
    item=dataset[n]
    path=base/'repo'
    path.mkdir()
    with tarfile.open(B/'archives'/f'{n}.tar.gz') as arc:
        root=arc.getmembers()[0].name.split('/')[0]
        assert root.endswith(item['base_commit']),(k,root)
        for f in arc:
            if not f.isfile():continue
            f.name=f.name.partition('/')[2]
            arc.extract(f,path,filter='data')
    for label in ['base','head']:
        if label=='head':
            env=dict(os.environ,GIT_CEILING_DIRECTORIES=str(base))
            subprocess.run(['git','apply','--whitespace=nowarn','-'],input=item['code_patch'],
                           text=True,cwd=path,env=env,check=True,capture_output=True)
        yield label,path

def run(path,src,paths):
    libs=[]
    for i,d in enumerate(paths):
        assert Path(d).resolve().is_relative_to('/root/lby-docker') and Path(d).is_dir()
        libs+=['-v',f'{d}:/libraries/{i}:ro']
    names=':'.join(f'/libraries/{i}' for i in range(len(paths)))
    command=['docker','run','--rm','--pull=never','--network=none','--read-only',
        '--tmpfs','/tmp:rw,nosuid,nodev,size=100m','--cap-drop=ALL','--security-opt=no-new-privileges',
        '--pids-limit=96','--memory=1g','--cpus=1','--user=65534:65534','--workdir=/workspace',
        '-v',f'{path}:/workspace:ro','-v',f'{Path(".deps").resolve()}:/deps:ro',
        *libs,'-e','LIBRARIES='+names,'-e','PYTHONHASHSEED=0','-e','OPENBLAS_NUM_THREADS=1',
        '-e','OMP_NUM_THREADS=1','-e','MPLBACKEND=Agg','-e','PYTHONDONTWRITEBYTECODE=1','-e','HOME=/tmp','-e','PYTEST_DISABLE_PLUGIN_AUTOLOAD=1',
        '--entrypoint','python','-i',IMAGE,'-c',
        "import sys;open('/tmp/test_delivery.py','w').write(sys.stdin.read())\n"+CONTAINER]
    p=subprocess.run(command,input=src,text=True,capture_output=True,timeout=65)
    if p.returncode:raise RuntimeError(p.stderr[-380:])
    return json.loads(p.stdout.rsplit('RESULTS=',1)[-1])

def score(k):
    trials=json.loads(Path('.cache/locked.json').read_text())[k]
    out=Path('.scores',k+'.json')
    if out.exists():return
    result={name:{} for name in trials}
    with tempfile.TemporaryDirectory(dir=Path('.cache').absolute()) as temp:
        for label,repo in commands(k,Path(temp)):
            known={}
            for name,body in trials.items():
                if body not in known:known[body]=run(repo,body,json.loads(Path('mounts.json').read_text())[k])
                result[name][label]=known[body]
    save(out,result)
    print('scored',k,flush=True)

if __name__=='__main__':
    assert os.environ['DOCKER_HOST']=='unix:///run/mutate-docker.sock'
    assert subprocess.check_output(['docker','info','--format','{{.DockerRootDir}}'],text=True).strip()=='/root/lby-docker'
    B=Path(os.environ['B'])
    dataset=json.loads((B/'data.json').read_text())
    keys=[k for k in json.loads(Path('.cache/locked.json').read_text()) if '__' not in k]
    with futures.ThreadPoolExecutor(4) as workers:list(workers.map(score,keys))
