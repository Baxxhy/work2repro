"""Standalone scorer on the machine holding the original benchmark and images."""
import concurrent.futures as pool
import json,os,subprocess,sys
from pathlib import Path

CHECK=r"""
import json,sys,os
out={}
ns={'__name__':'candidate'}
changed=json.loads(os.environ.pop('CHANGED_FILES'))
try:
    exec(sys.stdin.read(),ns)
    assert callable(ns['target'])
    cases=list(ns['build_cases']())
    for i,c in enumerate(cases):
        if set(c)!={'args','kwargs'}:raise ValueError("case schema")
        try:
            ns['check_case'](c)
            out[str(i)]='pass'
        except AssertionError:out[str(i)]='reject'
        except BaseException as e:out[str(i)]=type(e).__name__
    loaded=sorted({os.path.realpath(m.__file__) for m in list(sys.modules.values()) if getattr(m,'__file__',None) and str(m.__file__).endswith('.py')})
    evidence=[f for f in loaded if any(f.endswith('/'+name) for name in changed)]
    print('CASES='+json.dumps(dict(tests=out,trace=ns.get('_TRACE',{}),loaded=evidence,root=os.getcwd())))
except BaseException as e:
    print('CASES='+json.dumps(dict(tests={},error=type(e).__name__+': '+str(e).split('\n')[0][:140])))
"""

TRUSTED=r"""
import json,os,sys,subprocess,tempfile
data=json.load(sys.stdin)
roots=[d for d in ['/testbed','/root/my_repo'] if os.path.exists(d+'/.git') and
       subprocess.check_output(['git','rev-parse','HEAD'],cwd=d,text=True).strip().startswith(data['commit'])]
roots=list(dict.fromkeys(map(os.path.realpath,roots)))
if not roots:raise ValueError('revision mismatch')
changed=sorted({line[6:] for patch in data['patches'] for line in patch.splitlines() if line.startswith('+++ b/')})
for root in roots:
    for patch in data['patches']:
        if not patch.strip():continue
        r=subprocess.run(['git','apply','--whitespace=nowarn','-'],cwd=root,input=patch,text=True,capture_output=True)
        if r.returncode:
            print('VERSION='+json.dumps({'infra':r.stderr[:200]}))
            sys.exit()
root=roots[0]
os.chdir(root)
env=dict(os.environ,PYTHONPATH=root+':'+root+'/src',PYTHONHASHSEED='0',PYTHONDONTWRITEBYTECODE='1',CHANGED_FILES=json.dumps(changed))
results={}
for tag,src in data['tests'].items():
    with tempfile.TemporaryDirectory() as td:
        try:
            r=subprocess.run([sys.executable,'-B','-c',data['check']],env=dict(env,HOME=td,MPLBACKEND='Agg'),
                             input=src,text=True,capture_output=True,timeout=45)
            results[tag]=json.loads(r.stdout.rsplit('CASES=',1)[-1])
        except Exception as e:results[tag]=dict(tests={},error=type(e).__name__)
print('VERSION='+json.dumps(results))
"""

def run(job):
    key,variant,patches=job
    repo=key.split('__')[1].split('.')[0].replace('-','_')
    image='libercoders/featurebench-specs_'+repo+'-instance_'+images[repo]
    tests={v:code for code,v in {code:tag for tag,code in trials[key].items()}.items()}
    cfg=dict(tests=tests,patches=patches,commit=key.split('.')[1],check=CHECK)
    cmd=['docker','run','--rm','--pull=never','--network=none','--security-opt=no-new-privileges',
         '--cap-drop=ALL','--pids-limit=160','--memory=3g','--cpus=2','-e','OPENBLAS_NUM_THREADS=1',
         '-e','OMP_NUM_THREADS=1','-e','PYTHONHASHSEED=0','-i','--entrypoint','bash',image,'-lc','python -B -c "$1"','_',TRUSTED]
    try:
        p=subprocess.run(cmd,input=json.dumps(cfg),capture_output=True,text=True,timeout=240)
        if p.returncode:raise RuntimeError(p.stderr[-350:])
        rows=json.loads(p.stdout.rsplit('VERSION=',1)[1])
        if 'infra' not in rows:
            rows={n:rows[next(t for t,v in tests.items() if v==s)] for n,s in trials[key].items()}
    except Exception as e:rows={'infra':str(e)[:400]}
    print(json.dumps([key,variant,rows]),flush=True)

if __name__=='__main__':
    assert os.environ['DOCKER_HOST']=='unix:///run/mutate-docker.sock'
    assert subprocess.check_output(['docker','info','--format','{{.DockerRootDir}}'],text=True).strip()=='/root/lby-docker'
    trials,images,done=json.load(sys.stdin)
    data=[json.loads(line) for line in Path('data/full_set.jsonl').read_text().splitlines()]
    jobs=[]
    for k in trials:
        if '__' not in k:continue
        instance,main=k.rsplit('_',1)
        group=[r for r in data if r['instance_id']==instance]
        selected=next(r for r in group if r['spec']['spec_id']==main)
        gold=[selected['mask_patch'],selected['gold_patch']]
        jobs.append((k,'gold',gold))
        jobs.extend((k,r['spec']['spec_id'],gold+[r['mutant_patch']]) for r in group)
    with pool.ThreadPoolExecutor(8) as p:
        list(p.map(run,[job for job in jobs if list(job[:2]) not in done]))
