"""Independent Python entry instrumentation and paired version scoring. No model calls."""
from base import *
import evaluate_te as te,evaluate_sg as sg,restore_env as restore
import ast
te.B=Path(os.environ['B'])
te.dataset=read(te.B/'data.json')
te.CONTAINER=te.CONTAINER.replace("class Recorder:", "os.chdir('/tmp')\nclass Recorder:").replace("report.nodeid.split('::')[-1]","report.nodeid.partition('::')[-1]").replace("trace=rec.trace","trace=hits")
sg.CHECK=sg.CHECK.replace("except AssertionError:out[str(i)]='reject'","except AssertionError as e:out[str(i)]='reject';errors[str(i)]=str(e)[:220]").replace("except BaseException as e:out[str(i)]=type(e).__name__","except BaseException as e:out[str(i)]=type(e).__name__;errors[str(i)]=str(e)[:220]").replace("trace=ns.get('_TRACE',{})","trace=hits,errors=errors")
sg.TRUSTED=sg.TRUSTED.replace("root=roots[0]","import shutil\nfor rr in roots:\n    if os.path.isdir(rr+'/.git'):shutil.rmtree(rr+'/.git')\nroot=roots[0]")
original=te.CONTAINER
checksrc=sg.CHECK
profile="""
import sys
hits={}
errors={}
def count_entry(frame,event,arg):
    if event=='call':
        code=frame.f_code
        if code.co_name in names:
            for path,name in entries:
                if code.co_filename.endswith('/'+path) and code.co_name==name.split('.')[-1] and ('.' not in name or getattr(code,'co_qualname',name).endswith(name)):
                    key=path+':'+name
                    hits[key]=hits.get(key,0)+1
names={name.split('.')[-1] for path,name in entries}
sys.setprofile(count_entry)
"""
def pre(k):return 'entries='+repr([tuple(e.rsplit(':',1)) for e in data[k]['entries'] if ':' in e])+'\n'+profile
def seed(k,arm):
    p=Path('.runs',k,arm)
    for f in sorted(p.glob('tools/*/test.py'),key=lambda f:int(f.parent.name)):
        s=f.read_text()
        if s.strip():
            return f
    return p/'final.py'
def freeze_group(k,arms):
    results={}
    for a in arms:
        p=Path('.runs',k,a)
        if not (p/'done.json').exists():return {}
        s=(p/'final.py').read_text()
        assert hashlib.sha256(s.encode()).hexdigest()==read(p/'done.json')['sha']
        results[a]=s
        if a in ['B0','D1']:results['draft'+a]=seed(k,a).read_text()
    return results
def score_te(k,suites):
    import types
    # local function globals per task, shared helpers remain unchanged
    execute=types.FunctionType(te.run.__code__,dict(te.run.__globals__,CONTAINER=pre(k)+original))
    out={a:{} for a in suites}
    with tempfile.TemporaryDirectory(dir=Path('.cache').absolute()) as td:
        for label,repo in te.commands(k,Path(td)):
            if label=='base':restore.install_metadata(repo)
            known={}
            for a,src in suites.items():
                if src not in known:known[src]=execute(repo,src,envs[k]['mounts'])
                out[a][label]=known[src]
    return out
def score_sg(k,suites):
    inst,marker=k.rsplit('_',1)
    records=groups[inst]
    choice=next(x for x in records if x['spec']['spec_id']==marker)
    stamps=[choice['mask_patch'],choice['gold_patch']]
    versions=[('gold',stamps)]+[(x['spec']['spec_id'],stamps+[x['mutant_patch']]) for x in records]
    unique={src:a for a,src in suites.items()}
    config=dict(tests={a:s for s,a in unique.items()},commit=k.split('.')[1],check=pre(k)+checksrc)
    def version(row):
        label,patches=row
        cmd=['docker','run','--rm','--pull=never','--network=none','--security-opt=no-new-privileges','--cap-drop=ALL','--pids-limit=160','--memory=3g','--cpus=2','-e','OPENBLAS_NUM_THREADS=1','-e','OMP_NUM_THREADS=1','-e','PYTHONHASHSEED=0','-i','--entrypoint','bash',envs[k]['source'],'-lc','python -B -c "$1"','_',sg.TRUSTED]
        p=subprocess.run(cmd,input=json.dumps(dict(config,patches=patches)),capture_output=True,text=True,timeout=400)
        if p.returncode:raise RuntimeError(p.stderr[-320:])
        result=json.loads(p.stdout.rsplit('VERSION=',1)[-1])
        if 'infra' in result:raise RuntimeError(str(result))
        return label,result
    with cf.ThreadPoolExecutor(3) as ex: reports=dict(ex.map(version,versions))
    return {a:{v:t[unique[s]] for v,t in reports.items()} for a,s in suites.items()}
def score(k,arms):
    src=freeze_group(k,arms)
    if not src:return
    folder=Path('.score',k)
    hashes={a:hashlib.sha256(s.encode()).hexdigest() for a,s in src.items()}
    if all((folder/(a+'.json')).exists() for a in src):
        assert all(read(folder/(a+'.json'))['sha']==val for a,val in hashes.items())
        return
    results=(score_sg if '__' in k else score_te)(k,src)
    for a,r in results.items():save(folder/(a+'.json'),dict(sha=hashes[a],versions=r))
    print(k,len(src),'scored',flush=True)
if __name__=='__main__':
    check()
    groups={}
    for line in Path(os.environ['W'],'benchmarks/SpecGuardBench/data/full_set.jsonl').read_text().splitlines():
        record=json.loads(line);groups.setdefault(record['instance_id'],[]).append(record)
    arms=sys.argv[1:]
    todo=TASKS.copy()
    while todo:
        ready=[k for k in todo if freeze_group(k,arms)]
        parallel(lambda k:score(k,arms),ready,6)
        for k in ready:todo.remove(k)
        if todo:time.sleep(5)
