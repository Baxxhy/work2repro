from backend import *
import concurrent.futures as cf,sys
data=read('.private/input.json')
envs=read('.private/runtime.json')
import evaluate_te as te,evaluate_sg as sg,restore_env as restore
import ast,shutil
te.CONTAINER=te.CONTAINER.replace("str(report.longrepr).splitlines()[-1][:150]", "str(report.longrepr)")
sg.CHECK=sg.CHECK.replace("import json,sys,os","import json,sys,os,traceback").replace("str(e).split('\\n')[0][:140]","traceback.format_exc()")
te.B=Path(os.environ['B'])
te.dataset=read(te.B/'data.json')
te.CONTAINER=te.CONTAINER.replace("class Recorder:", "os.chdir('/tmp')\nclass Recorder:").replace("report.nodeid.split('::')[-1]","report.nodeid.partition('::')[-1]").replace("trace=rec.trace","trace=hits")
sg.CHECK=sg.CHECK.replace("except AssertionError:out[str(i)]='reject'","except AssertionError as e:out[str(i)]='reject';errors[str(i)]=traceback.format_exc()").replace("except BaseException as e:out[str(i)]=type(e).__name__","except BaseException as e:out[str(i)]=type(e).__name__;errors[str(i)]=traceback.format_exc()").replace("trace=ns.get('_TRACE',{})","trace=hits,errors=errors")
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
def score(k):
    p=Path('.runs',phase,k)
    d=read(p/'done.json')
    suites={a:(p/(a+'.py')).read_text() for a in ('draft','final')}
    digest={a:hashlib.sha256((p/(a+'.py')).read_bytes()).hexdigest() for a in suites}
    assert digest['final']==d['sha']
    path=Path('.scores',phase,k+'.json')
    if path.exists():
        assert read(path)['sha']==digest
        return
    for i in range(3):
        try:
            results=(score_sg if '__' in k else score_te)(k,suites)
            save(path,dict(sha=digest,results=results));print(k,'scored',flush=True);return
        except Exception as ex:
            save(Path('.scores',phase,'errors',k+str(i)+'.json'),dict(error=str(ex)))
            if i==2:raise
if __name__=='__main__':
    guard();phase=sys.argv[1]
    groups={}
    for line in Path(os.environ['G'],'data/full_set.jsonl').read_text().splitlines():
        record=json.loads(line);groups.setdefault(record['instance_id'],[]).append(record)
    ids=read('experiment_config.json')['smoke'] if phase.startswith('smoke') else Path('sample.txt').read_text().split()
    assert all(Path('.runs',phase,k,'done.json').exists() for k in ids)
    with cf.ThreadPoolExecutor(6) as pool:list(pool.map(score,ids))
