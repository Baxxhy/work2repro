from results import *
from export import export
from model import save
from collections import Counter
arms='B0 draftB0 B1 D1 draftD1 D2 D1R Full'.split()
def checked(p):
    req=read(p/'request.json');res=read(p/'result.json')
    header=(p/'stderr').read_text().split('\nuser\n')[0]
    assert res['model']==req['model']=='gpt-6-luna' and res['effort']==req['effort']=='medium'
    assert 'model_reasoning_effort="medium"' in req['cmd'] and 'model: gpt-6-luna' in header and 'reasoning effort: medium' in header
    return res['tokens']
def collect():
    export('正式',arms)
    results=read('正式判定-12-22.json')
    usages=[];ids=[];flows=[];pairs=[];files=[]
    for k in keys:
        bench=catalog[k]['benchmark']
        for a in arms:
            if a.startswith('draft'):continue
            p=Path('.runs',k,a)
            par='D1' if a in ('D1','Full','D1R') else 'B0'
            meta=read(p/'done.json')
            pre=read(p/'inherit.json') if (p/'inherit.json').exists() else {}
            h=pre.get('stats',{})
            src=results[k]['draft'+par]['sha']
            if pre:assert src==pre['sha']
            rs=[checked(f.parent) for f in p.glob('calls/*/result.json')]
            assert sum(rs)+h.get('tokens',0)==meta['tokens'] and len(rs)+meta.get('missing',0)+h.get('steps',0)==meta['steps']<=16
            results[k][a]['usage']['tools']+=pre.get('tools',0)
            changed=src!=meta['sha']
            u=dict(task=k,bench=bench,arm=a,prefix=par,inherited=h.get('steps',0),physical=len(rs)+meta.get('missing',0),headers=len(rs),steps=meta['steps'],tools=results[k][a]['usage']['tools'],tokens=meta['tokens'],wall=round(meta['wall'],2),status=meta['status'],changed=int(changed),initial=src,final=meta['sha'],trajectory=str(p/'traj.json'))
            usages.append(u)
            if a not in ('D1','D2','Full'):continue
            t=read(p/'before.json') if (p/'before.json').exists() else dict(trace=dict(calls=[],errors={}),links=[],trials=[])
            aft=read(p/'after.json') if (p/'after.json').exists() else dict(trace=dict(calls=[]),links=[],trials=[])
            plans=read(p.parent/'D1'/'plan.json')['relations'] if par=='D1' else []
            before=cases(k,'draft'+par,results[k]['draft'+par]['versions'])
            end=cases(k,a,results[k][a]['versions'])
            base=dict(task=k,bench=bench,arm=a)
            calls=t['trace']['calls']
            def link(r,b):
                return next((l['bindings'] for l in b['links'] if l['relation']==r['id']),[])
            for r in plans:
                binds=link(r,t)
                ids.append(dict(**base,relation=r['id'],kind=r['kind'],quote=int(r['quoted']),bindings=len(binds),call_ids=json.dumps([x['ids'] for x in binds]),raw_distinct=sum(x['raw_equal'] is False for x in binds),same_as_expected=sum(x['agrees'] is True for x in binds),final_bindings=len(link(r,aft))))
            for i,z in enumerate(t['trials']):
                c=z['candidate'] if isinstance(z['candidate'],dict) else {}
                j=c.get('to');d=c.get('from')
                linked=[r['id'] for r in plans if r['quoted'] and any(j in b['ids'] and (d is None or d in b['ids']) for b in link(r,t))]
                final=next((v['status'] for v in aft['trials'] if v['candidate']==c),'not matched')
                gain=int(end['strict']>before['strict']);hit=int(end['hit']>before['hit'])
                ok=z['status'] in ('weak','overstrict','accepted','rejected')
                flag=z['status'] in ('weak','overstrict')
                fix=changed and (z['status'],final) in [('weak','rejected'),('overstrict','accepted')]
                pairs.append(dict(**base,trial=i,relations=json.dumps(linked),receiver=j,donor=d,op=c.get('op'),verdict=c.get('verdict'),quoted=int(bool(z.get('quoted'))),outcome=z['status'],after=final,executed=int('outcome' in z),decidable=int(ok),flag=int(flag),draft_changed=int(changed),resolved=int(fix),task_hit_gain=hit,task_strict_gain=gain))
            subset=[x for x in pairs if x['task']==k and x['arm']==a]
            why='no draft' if not (p/'before.json').exists() else ('no direct call / setup' if t['trace']['errors'] else 'no direct call') if not calls else 'not requested' if a=='D1' else 'no usable proposal' if not subset else '|'.join(sorted(set(x['outcome'] for x in subset)))
            flows.append(dict(**base,plans=len(plans),anchored=sum(r['quoted'] for r in plans),bound=sum(bool(link(r,t)) for r in plans),bound_final=sum(bool(link(r,aft)) for r in plans),calls=len(calls),final_calls=len(aft['trace']['calls']),assertions=len(t['trace'].get('assertions',[])),candidates=len(subset),executed=sum(x['executed'] for x in subset),judged=sum(x['decidable'] for x in subset),flags=sum(x['flag'] for x in subset),resolved=sum(x['resolved'] for x in subset),changed=int(changed),strict_gain=end['strict']-before['strict'],hit_gain=end['hit']-before['hit'],reason=why))
    save('正式判定-12-22.json',results)
    report(results,'正式')
    for label,rows in [('调用核验',usages),('关系追踪',ids),('对抗追踪',pairs),('机制逐题',flows)]:
        if rows:write(label,rows)
    for sub in ('D1','Full','D2'):
        g=[r for r in flows if r['arm']==sub]
        print(sub,[(x,sum(r[x] for r in g),sum(bool(r[x]) for r in g)) for x in list(g[0])[3:-3]])
    print('physical',sum(x['physical'] for x in usages))
    for p in sorted(Path('.runs').glob('*/*/done.json')):
        root=p.parent
        for f in sorted(root.rglob('*')):
            if f.is_file():files.append(dict(path=str(f),bytes=f.stat().st_size,sha256=hashlib.sha256(f.read_bytes()).hexdigest()))
    write('私有轨迹索引',files)
if __name__=='__main__':collect()
