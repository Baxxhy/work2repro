"""One additional generation per still unexecutable case. Preserve first-pass scores separately."""
from finish import *
from eval_pipeline.models import NON_EXECUTION_KINDS
def broken(r,k):
    f=pfile(r,k,'gold')
    if not f.exists() or technical(f):return False
    return read(f)['kind'] in NON_EXECUTION_KINDS
def identify():
    return [k for k in bad if broken(root/('replay' if k in reuse else 'new_replay'),k)]
def patch_kwargs(k,dest):
    import ast
    assert k==('mlflow__mlflow.93dab383.test_genai_metrics.5f107830.lv1','S11')
    data=read(bfile(orig,k))
    cert=data['certificates'][k[1]]
    oldcode=cert['code']
    t=ast.parse(oldcode)
    fn,=[a for a in t.body if isinstance(a,ast.FunctionDef) and a.name=='build_cases']
    d,=[a.value for a in ast.walk(fn) if isinstance(a,ast.Yield) and isinstance(a.value,ast.Dict)
        and len(a.value.keys)==1 and isinstance(a.value.keys[0],ast.Constant) and a.value.keys[0].value=='args']
    frag=ast.get_source_segment(oldcode,d)
    assert frag.endswith('}') and oldcode.count(frag)==1
    newcode=oldcode.replace(frag,frag[:-1]+", 'kwargs': {}}")
    d.keys.append(ast.Constant('kwargs'))
    d.values.append(ast.Dict(keys=[],values=[]))
    assert ast.dump(ast.parse(newcode))==ast.dump(t)
    compile(newcode,'<corrected case>','exec')
    cert['code']=newcode
    dest.write_text(json.dumps(data,ensure_ascii=False))
def supplement(name,ks,n):
    assert ks and all(k in bad for k in ks)
    for k in ks:
        assert broken(root/('replay' if k in reuse else 'new_replay'),k)
        assert k not in gen or (root/'audit'/f'{stem(k)}.json').exists()
        a=root/'audit'/f'{stem(k)}.json'
        if a.exists() and not (root/(name+'_first_audit')/a.name).exists():
            (root/(name+'_first_audit')).mkdir(exist_ok=True)
            shutil.copy2(a,root/(name+'_first_audit')/a.name)
    if name=='extra1':
        # No changes to inputs, expected results or the oracle. The runner requires both keys.
        assert len(ks)==1
        g=setup_run(name+'_gen',ks,[],1)
        patch_kwargs(ks[0],bfile(g,ks[0]))
        (root/'extra1_gen.log').write_text('format-only correction: missing kwargs={} in one case; no LLM call.\n')
    else:
        g=one_pass(name+'_gen',ks,[2],n)
    ready=[]
    for k in ks:
        if not has(g,k):continue
        if name=='extra1':
            ready.append(k)
            continue
        a=read(root/'audit'/f'{stem(k)}.json')
        assert a['files'] and a['model']=='gpt-6-luna' and all(i['original_code_verified'] and i['source_changed'] for i in a['files'])
        for p in [old/'audit',root/(name+'_first_audit')]:
            if (p/f'{stem(k)}.json').exists():assert a['prompt_sha256']==read(p/f'{stem(k)}.json')['prompt_sha256']
        ready.append(k)
    if ready:one_pass(name+'_replay',ready,[3],n,{k:g for k in ready})
    log('extra complete',len(ks),len(ready))
def combine():
    first=root/'merged291'
    firsttab=table(first)
    statuses={(s['instance'],s['spec']):s for s in read(root/'recovered.json')}
    alt={}
    seen=set()
    for g in sorted(root.glob('extra*_gen')):
        for item in read(g/'run_metadata.json')['spec_subset']:
            k=tuple(item)
            assert k not in seen and k in bad and firsttab[k]['valid_cert'] is None and firsttab[k]['cert_broken']
            seen.add(k)
            r=root/(g.name[:-4]+'_replay')
            if has(r,k) and not any(technical(pfile(r,k,a)) for a in arms(k)):
                alt[k]=r
    assert seen==set(identify())
    name='supplement291'
    altroot=setup_run(name,list(past),[4,5],1)
    for k in past:
        r=alt.get(k,first)
        if bfile(r,k).exists():link(bfile(r,k),bfile(altroot,k))
        for f in (r/P).glob(stem(k)+'_*.json'):link(f,altroot/P/f.name)
        if k in alt:statuses[k].update(source=r.name[:-7]+'_gen',replay=r.name,technical=[])
    run(name,[4,5],1)
    now=table(altroot)
    assert now.keys()==firsttab.keys() and all(now[k]==firsttab[k] for k in firsttab if k not in alt)
    for k,x in statuses.items():
        x.update({key:now[k][key] for key in ('has_certificate','gold_kind','mutant_kind','valid_cert','gold_firing')})
    (root/'supplement.json').write_text(json.dumps(list(statuses.values()),indent=2))
    log('supplement scored',read(altroot/'eval_reports/summary.json')['counts'],'unresolved',[k for k in now if now[k]['valid_cert'] is None])
if __name__=='__main__':
    if sys.argv[1]=='combine':combine()
    elif sys.argv[1]=='list':print(identify())
    else:
        assert sys.argv[1].startswith('extra') and sys.argv[1].isalnum()
        earlier={tuple(k) for g in root.glob('extra*_gen') if g.name!=sys.argv[1]+'_gen' for k in read(g/'run_metadata.json')['spec_subset']}
        ks=[k for k in identify() if k not in earlier]
        if sys.argv[1]=='extra1':ks=[k for k in ks if k[0].split('.')[2]=='test_genai_metrics' and k[1]=='S11']
        supplement(sys.argv[1],ks,int(sys.argv[2]))
