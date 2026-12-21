"""Post-score diagnostic only. Replay frozen observations without editing generated code."""
import concurrent.futures as pool
import os, json, shlex, subprocess, tempfile
from pathlib import Path
import evaluate_te as te
from model import save

CHECK = r"""
import sys,json
ns={'__name__':'candidate'}
out={}
try:
    exec(sys.stdin.read(),ns)
    if 'build_cases' in ns:
        cases=list(ns['build_cases']())
        pairs=[(*ns['_checks'][id(c)],(c,)) for c in cases]
    else:
        pairs=[(f,ns['accept_'+n[8:]],()) for n,f in sorted(ns.items()) if n.startswith('observe_')]
    for i,(read,accept,args) in enumerate(pairs):
        try:
            v=read(*args)
            record={'value':repr(v)[:200], 'type':type(v).__name__}
            record['ok']=bool(accept(v))
        except BaseException as e:
            record={'error':type(e).__name__}
        out[str(i)]=record
except BaseException as e:
    out={'setup':type(e).__name__}
print('CASES='+json.dumps(out))
"""

def sg_results(tests):
    source=Path('evaluate_sg.py').read_text().split("if __name__==")[0]
    source += '\nCHECK='+repr(CHECK)+"""
assert subprocess.check_output(['docker','info','--format','{{.DockerRootDir}}'],text=True).strip()=='/root/lby-docker'
trials,images=json.load(sys.stdin)
jobs=[]
for line in Path('data/full_set.jsonl').read_text().splitlines():
    r=json.loads(line)
    k=r['instance_id']+'_'+r['spec']['spec_id']
    if k in trials:
        gold=[r['mask_patch'],r['gold_patch']]
        jobs.extend([(k,'reference',gold),(k,'fault',gold+[r['mutant_patch']])])
with pool.ThreadPoolExecutor(5) as p:list(p.map(run,jobs))
"""
    cmd='cd /root/Baxxhy/work2/benchmarks/SpecGuardBench && export DOCKER_HOST=unix:///run/mutate-docker.sock && python3 -c '+shlex.quote(source)
    payload=[{k:g for k,g in tests.items() if '__' in k},json.loads(Path('sg_catalog.json').read_text())]
    raw=subprocess.check_output(['ssh','-o','ClearAllForwardings=yes','4x3090',cmd],input=json.dumps(payload),text=True)
    result={}
    for line in raw.splitlines():
        k,ver,row=json.loads(line)
        assert 'infra' not in row,row
        result.setdefault(k,{})[ver]=row
    return result

def te_results(k):
    result={}
    with tempfile.TemporaryDirectory(dir=Path('.cache').absolute()) as root:
        for label,repo in te.commands(k,Path(root)):
            key='reference' if label=='head' else 'fault'
            result[key]={arm:te.run(repo,src) for arm,src in tests[k].items()}
    return k,result

if __name__=='__main__':
    assert os.environ['DOCKER_HOST']=='unix:///run/mutate-docker.sock'
    assert subprocess.check_output(['docker','info','--format','{{.DockerRootDir}}'],text=True).strip()=='/root/lby-docker'
    tests={k:{n:v for n,v in row.items() if n.endswith('_final')} for k,row in json.loads(Path('.cache/locked.json').read_text()).items()}
    te.B=Path(os.environ['B'])
    te.dataset=json.loads((te.B/'data.json').read_text())
    hooks = r"""
    def pytest_runtest_call(self,item):
        def read(frame,event,arg):
            if (event=='call' and frame.f_code.co_filename=='/tmp/test_delivery.py'
                    and frame.f_code.co_name.startswith("accept_")):
                v=frame.f_locals['y']
                seen[item.name.split('_')[-1]]={'value':repr(v)[:200],'type':type(v).__name__}
        sys.setprofile(read)

    def pytest_runtest_makereport(self,item,call):
        if call.when!='call':return
        sys.setprofile(None)
        idx=item.name.split('_')[-1]
        if idx in seen:seen[idx]['ok']=call.excinfo is None
        elif call.excinfo:seen[idx]={'error':call.excinfo.type.__name__}

"""
    te.CONTAINER=te.CONTAINER.replace('rec=Recorder()',hooks+'seen={}\nrec=Recorder()').replace(
        'dict(tests=rec.tests,errors=rec.errors,rc=int(rc))',"seen or {'setup':'collection'}")
    with pool.ThreadPoolExecutor(5) as workers:
        remote=workers.submit(sg_results,tests)
        rows=dict(workers.map(te_results,[k for k in tests if '__' not in k]))
        rows.update(remote.result())
    assert rows.keys()==tests.keys()
    save('观测回放-12-21.json',rows)
