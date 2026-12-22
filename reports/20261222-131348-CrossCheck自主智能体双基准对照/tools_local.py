"""Read call examples and execute inside the designated disconnected containers."""
import os,json,subprocess,shlex,tempfile,threading,hashlib,inspect
from plan import read,Path
from model import save
import evaluate_te as te,restore_env
te.B=Path(os.environ['B'])
te.dataset={i:dict(base_commit=r.get("base_commit")) for i,r in enumerate(read(te.B/"data.json")) if r}
te.CONTAINER=te.CONTAINER.replace('class Recorder:',"os.chdir('/tmp')\nclass Recorder:")
slots=threading.Semaphore(6)

def examples(root,terms):
    import os
    from pathlib import Path
    acc=[]
    for p in Path(root).rglob('*.py'):
        if p.is_symlink() or 'test' not in p.name or not p.is_file() or p.stat().st_size>500000:continue
        lines=p.read_text(errors='ignore').splitlines()
        for i,line in enumerate(lines):
            hits=sum(t in line for t in terms if t)
            if hits:
                acc.append((-hits,str(p.relative_to(root)),i,'\n'.join(lines[max(0,i-4):i+8])[:850]))
                break
    return sorted(acc)[:5]

def remote(k,src,terms):
    payload=Path('evaluate_sg.py').read_text().split("if __name__==")[0]+'''
k,images,src,terms=json.load(sys.stdin)
assert subprocess.check_output(['docker','info','--format','{{.DockerRootDir}}'],text=True).strip()=='/root/lby-docker'
instance,main=k.rsplit('_',1)
for line in open("data/full_set.jsonl"):
    row=json.loads(line)
    if row['instance_id']==instance and row['spec']['spec_id']==main:
        mask=row['mask_patch']
        break
else:raise ValueError(k)
trials={k:{'probe':src}}
if not src:
    CHECK=EXAMPLES+"\\nprint('CASES='+json.dumps({'usage':examples('.',"+repr(terms)+")}))"
run((k,'mask',[mask]))
'''
    payload='EXAMPLES='+repr('import json\n'+inspect.getsource(examples))+'\n'+payload
    cmd='unset DOCKER_CONTEXT; cd /root/Baxxhy/work2/benchmarks/SpecGuardBench && export DOCKER_HOST=unix:///run/mutate-docker.sock && python3 -c '+shlex.quote(payload)
    out=subprocess.check_output(['ssh','-o','ClearAllForwardings=yes','4x3090',cmd],input=json.dumps([k,read('sg_catalog.json'),src,terms]),text=True,timeout=150)
    r=json.loads(out.splitlines()[-1])[-1]
    if 'infra' in r:raise RuntimeError(str(r))
    return r['probe']

def tool(k,path,src='',terms=None):
    terms=[t for t in terms or [] if isinstance(t,str) and t][:6]
    dst=path/(hashlib.sha256(json.dumps([src,terms]).encode()).hexdigest()+'.tool')
    if dst.exists():return read(dst)
    with slots:
        if '__' in k:r=remote(k,src,terms)
        else:
            with tempfile.TemporaryDirectory(dir=Path('.cache').absolute()) as td:
                _,repo=next(te.commands(k,Path(td)))
                restore_env.install_metadata(repo)
                if src:r=te.run(repo,src,restore_env.mounts(te.B,k,read('mounts.json')[k]))
                else:r=dict(usage=examples(repo,terms))
    save(dst,r)
    return r
