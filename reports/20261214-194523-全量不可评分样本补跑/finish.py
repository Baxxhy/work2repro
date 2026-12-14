"""Retry only absent certificates or technical execution failures. Never select on outcome quality."""
from prepare import *
import subprocess,os,time,sys
os.chdir(root)
manifest=read(root/'manifest.json')
bad={(x['instance'],x['spec']):x for x in manifest}
gen=[k for k,x in bad.items() if x['route']=='generate']
reuse=[k for k in bad if k not in gen]
past=table(orig)
assert set(bad)=={k for k,x in past.items() if x['valid_cert'] is None}
assert len(reuse)==34 and len(gen)==25
sys.path[:0]=[str(root.parent),str(root.parent/'SC-align')]
from eval_pipeline.stages.stage1_task_assembly import load_eval_tasks
from eval_pipeline.stages.stage3_proof_execution import select_control_mutants
specs={t.instance_id:t.surviving_specs for t in load_eval_tasks(orig)}
lim=read(orig/'run_metadata.json')['control_arm_k']
def arms(k):
    return ['gold','mutant']+['control_'+s.spec_id for s in select_control_mutants(k[1],specs[k[0]],lim)]
def bfile(r,k):return r/B/(stem(k)+'.json')
def pfile(r,k,a):return r/P/(stem(k)+'_'+a+'.json')
def has(r,k):
    f=bfile(r,k)
    if not f.is_file():return False
    try:v=read(f)
    except (ValueError,OSError):return False
    assert v['instance_id']==k[0] and v['model']=='gpt-6-luna'
    c=v.get('certificates',{})
    if not (set(c)=={k[1]} and c[k[1]].get('code','').strip()):return False
    if k in gen:
        a=read(root/'audit'/f'{stem(k)}.json')
        assert a['model']=='gpt-6-luna' and a['files'] and all(m['source_changed'] and m['original_code_verified'] for m in a['files'])
        original=old/'audit'/f'{stem(k)}.json'
        if original.exists():assert read(original)['prompt_sha256']==a['prompt_sha256']
    return True
def log(*args):print(ts(),*args,flush=True)
def alive(name):
    f=root/(name+'.pid')
    if not f.exists():return False
    cmd=Path('/proc')/f.read_text().strip()/'cmdline'
    return cmd.exists() and str(root).encode() in cmd.read_bytes()
def run(name,stages,n,skip=False):
    args=['bash','launch.sh',name,'--stages',*map(str,stages),'--n-concurrent',str(n)]
    if skip:args+=['--skip-existing']
    log(name,'start',args)
    with open(name+'.log','a') as out:
        proc=subprocess.Popen(args,stdout=out,stderr=subprocess.STDOUT)
        (root/(name+'.pid')).write_text(str(proc.pid))
        rc=proc.wait()
    log(name,'stop',rc)
    if rc:raise RuntimeError(name)
def setup_run(name,ks,stages,n):
    if not (root/name).exists():return prepare(name,ks,stages,n)
    assert read(root/name/'run_metadata.json')['spec_subset']==[list(k) for k in ks]
    return root/name
def one_pass(name,ks,stages,n,sources=None):
    r=setup_run(name,ks,stages,n)
    if sources:
        for k in ks:
            f=bfile(r,k)
            if not f.exists():shutil.copy2(bfile(sources[k],k),f)
            assert f.read_bytes()==bfile(sources[k],k).read_bytes()
    if not (r/'pipeline_stats.json').exists():run(name,stages,n,True)
    return r
def technical(f):
    if not f.is_file():return True
    v=read(f)
    return bool(v.get('error')) or v['kind'] in ('timeout','infra_error') and 'execution_failed:' not in (v.get('proof_output') or '')
def link(f,g):
    if g.exists():
        assert g.resolve()==f.resolve()
        return
    g.symlink_to(f)
def main():
    log('plan',len(bad),'arms',sum(len(arms(k)) for k in bad))
    while alive('regen'):time.sleep(10)
    sources={k:root/'replay' for k in reuse}
    for k in reuse:assert bfile(sources[k],k).read_bytes()==bfile(orig,k).read_bytes()
    for attempt in range(3):
        todo=[k for k in gen if k not in sources]
        if not todo:break
        g=root/'regen' if attempt==0 else one_pass('regen'+str(attempt+1),todo,[2],min(4,len(todo)))
        for k in todo:
            if has(g,k):sources[k]=g
        log('generation',attempt+1,len(sources)-len(reuse),[stem(k) for k in gen if k not in sources])
    newly=[k for k in gen if k in sources]
    if newly:
        fresh=one_pass('new_replay',newly,[3],6,sources)
    while alive('replay'):time.sleep(10)
    runs={k:(root/'replay' if k in reuse else fresh) for k in sources}
    for i in [1,2]:
        missing={k:[a for a in arms(k) if technical(pfile(r,k,a))] for k,r in runs.items()}
        keys=sorted(k for k in missing if missing[k])
        if not keys:break
        name=f'infra_retry{i}'
        log('technical retries',name,len(keys),sum(map(len,missing.values())))
        rr=setup_run(name,keys,[3],3)
        for k in keys:
            for a in arms(k):
                if a not in missing[k]:shutil.copy2(pfile(runs[k],k,a),pfile(rr,k,a))
        one_pass(name,keys,[3],3,sources)
        for k in keys:runs[k]=rr
    merged=setup_run('merged291',list(past),[4,5],1)
    status=[]
    for k in past:
        if k not in bad:
            link(bfile(orig,k),bfile(merged,k))
            for f in (orig/P).glob(stem(k)+'_*.json'):link(f,merged/P/f.name)
            continue
        src=sources.get(k)
        if src is None:
            src=next((root/s for s in ['regen3','regen2','regen'] if bfile(root/s,k).exists()),None)
        if src:link(bfile(src,k),bfile(merged,k))
        missing=[]
        if k in runs:
            for a in arms(k):
                f=pfile(runs[k],k,a)
                if f.exists():link(f,pfile(merged,k,a))
                if technical(f):missing.append(a)
        status.append(dict(**bad[k],source=src.name if src else None,replay=runs[k].name if k in runs else None,technical=missing))
    log('start scoring',len(list((merged/B).glob('*.json'))),len(list((merged/P).glob('*.json'))))
    run('merged291',[4,5],1)
    now=table(merged)
    assert set(now)==set(past) and all(now[k]==past[k] for k in past if k not in bad)
    for x in status:
        v=now[x['instance'],x['spec']]
        x.update({k:v[k] for k in ('has_certificate','gold_kind','mutant_kind','valid_cert','gold_firing')})
    (root/'recovered.json').write_text(json.dumps(status,indent=2))
    report=read(merged/'eval_reports/summary.json')['counts']
    assert report['certs']==291 and report['scorable']==232+sum(x['valid_cert'] is not None for x in status)
    log('completed',report,'unchanged',232,'unresolved',[(x['instance'],x['spec']) for x in status if x['valid_cert'] is None])
if __name__=='__main__':main()
