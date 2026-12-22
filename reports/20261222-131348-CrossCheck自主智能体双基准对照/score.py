"""Score only after all four final artifacts for a task have been committed."""
import concurrent.futures as cf,os,subprocess,time,traceback,hashlib
from plan import read,Path
from model import save
import restore_env as restore,evaluate_te as te
from draft import inject

def freeze(k):
    root=Path('.runs',k)
    if (root/'locked.json').exists():return True
    trials={}
    for d in '01':
        for b in '01':
            path=root/d/b/'final.json'
            if not path.exists():return False
            for arm,src in [(d+b,read(path)['code']),('seed'+d,read(root/d/'draft.json')['code'])]:
                try:trials[arm]=inject(src)
                except SyntaxError:trials[arm]=src
    save(root/'locked.json',trials)
    return True

def tejob(k):
    restore.tests[k]=read(Path('.runs',k,'locked.json'))
    restore.score(k)
    save(Path('.scores',k+'.json'),read(Path('.cache/restored',k+'.json')))

def sgjob(batch):
    save('.cache/locked.json',{k:read(Path('.runs',k,'locked.json')) for k in batch})
    with open('.cache/sg.log','a') as f:subprocess.run(['python3','-Bu','remote_score.py'],check=True,stdout=f,stderr=f)

if __name__=='__main__':
    assert os.environ['DOCKER_HOST']=='unix:///run/mutate-docker.sock'
    assert subprocess.check_output(['docker','info','--format','{{.DockerRootDir}}'],text=True).strip()=='/root/lby-docker'
    te.B=Path(os.environ['B'])
    te.dataset=read(te.B/'data.json')
    te.CONTAINER=te.CONTAINER.replace("report.nodeid.split('::')[-1]","report.nodeid.partition('::')[-1]")
    restore.paths={k:restore.mounts(te.B,k,v) for k,v in read('mounts.json').items()}
    restore.tests={}
    Path('.cache/restored').mkdir(parents=True,exist_ok=True)
    keys=Path('sample.txt').read_text().split()
    with cf.ThreadPoolExecutor(5) as ex:
        pending={};attempts=dict.fromkeys(keys,0)
        while True:
            for f in list(pending):
                if f.done():
                    del pending[f]
                    try:f.result()
                    except Exception:traceback.print_exc()
            active=sum(pending.values(),[])
            ready=[k for k in keys if k not in active and not Path('.scores',k+'.json').exists() and attempts[k]<2 and freeze(k)]
            batch=[k for k in ready if '__' in k][:5]
            if batch and not any('__' in k for k in active):
                for k in batch:attempts[k]+=1
                pending[ex.submit(sgjob,batch)]=batch
            for k in [k for k in ready if '__' not in k][:5-len(pending)]:
                attempts[k]+=1
                pending[ex.submit(tejob,k)]=[k]
            if not pending and all(attempts[k]>=2 or Path('.scores',k+'.json').exists() for k in keys):break
            time.sleep(5)
