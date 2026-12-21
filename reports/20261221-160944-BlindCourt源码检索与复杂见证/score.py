"""Post-freeze evaluation only. Never called by the generator."""
from replay import *
import csv
def sg_metrics(v,k):
    main=k.rsplit('_',1)[1]
    def states(ver):return [x[0] for x in ver.get('items',{}).values()]
    def ok(ver):return bool(states(ver)) and not ver.get('collection') and not ver.get('error')
    eligible=bool(v) and 'gold' in v and main in v and all(ok(z) for z in v.values())
    clean=eligible and all(x=='pass' for x in states(v['gold']))
    hit=eligible and any(x in ('error','reject') for x in states(v[main]))
    cross=eligible and any(x!='pass' for j,r in v.items() if j not in ('gold',main) for x in states(r))
    return dict(eligible=int(eligible),clean=int(clean),hit=int(hit),FP=int(eligible and not clean),Miss=int(eligible and not hit),cross=int(cross),strict=int(clean and hit and not cross))
def te_metrics(v,name):
    a,b=(v[j][name] for j in ('base','head'))
    valid=bool(a['items']) and not(a['collection'] or b['collection']) and a['items'].keys()==b['items'].keys()
    flip=[n for n,t in a['items'].items() if valid and t[0] in ('reject','fail') and b['items'][n][0]=='pass']
    clean=valid and all(x[0]=='pass' for x in b['items'].values())
    return dict(eligible=int(valid),clean=int(clean),hit=int(bool(flip)),strict=int(bool(flip) and clean),f2p=flip)
def judge(k,arms):
    for mode in (['masked'] if sg(k) else ['blackbox','aware']):
        for arm in arms:
            f=path(k)/(mode+'-'+arm+'.json')
            if not f.is_file():continue
            out=f.with_suffix('.grade')
            obj=read(f)
            sig=hashlib.sha256(f.read_bytes()).hexdigest()
            if out.exists() and read(out)['digest']==sig and not any('error' in a for a in read(out).values() if isinstance(a,dict)):continue
            data={'digest':sig}
            cache={}
            for label in ('draft','code'):
                code=obj.get(label)
                if not code or not code.strip():continue
                try:
                    if code not in cache:
                        if sg(k):
                            v=remote(k,'score',code=code,sg=True)
                            cache[code]=sg_metrics(v,k)
                        else:
                            v=te(k,{'result':dict(code=code)},True)
                            cache[code]=te_metrics(v,'result')
                        save(f.with_suffix('.'+label+'.evidence'),v)
                    data[label]=cache[code]
                except Exception as e:
                    data[label]={'error':type(e).__name__}
                    stamp(k,mode,arm,label,'score error',str(e)[-220:])
            save(out,data)
            stamp(k,mode,arm,'score',data.get('code',{}).get('strict','NA'))
def summarize(stage,arms):
    rows=[]
    for k in plan[stage]:
        for mode in (['masked'] if sg(k) else ['blackbox','aware']):
            for arm in arms:
                f=path(k)/(mode+'-'+arm+'.json')
                grade=f.with_suffix('.grade')
                data=read(grade) if grade.exists() else {}
                src=read(f) if f.exists() else {}
                if data:assert data['digest']==hashlib.sha256(f.read_bytes()).hexdigest()
                m=src.get('metrics',{});draft=data.get('draft',{});final=data.get('code',{})
                row=dict(task=k,repo=db[k]['repo'],mode=mode,arm=arm,generated=int(bool(src)),calls=len(src.get('events',[])),
                    submitted=int(m.get('submitted_cleanly',bool(src.get('code')))),probes=m.get('executed_witnesses',0),
                    revision=int(m.get('effective_revision',False)),backtracks=m.get('spec_backtracks',0),
                    draft_eligible=draft.get('eligible',0),initial_hit=draft.get('hit',0),initial_success=draft.get('strict',0),
                    eligible=final.get('eligible',0),hit=final.get('hit',0),success=final.get('strict',0),FP=final.get('FP',''),Miss=final.get('Miss',''),
                    retained=int(bool(draft.get('hit') and final.get('hit'))),
                    original_nodes=len(draft.get('f2p',[])),retained_nodes=len(set(draft.get('f2p',[])) & set(final.get('f2p',[]))),
                    issue='unsubmitted' if src and not src.get('code') else 'unscored' if not final.get('eligible') else '')
                rows.append(row)
    with (D/(stage+'-12-21.csv')).open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,fieldnames=rows[0].keys(),lineterminator='\n')
        w.writeheader();w.writerows(rows)
    groups={}
    for mode in ['masked','blackbox','aware']:
        for arm in arms:
            g=[x for x in rows if x['arm']==arm and x['mode']==mode]
            groups[mode+'_'+arm]=dict(n=len(g),**{a:sum(x[a] or 0 for x in g) for a in list(g[0])[4:-1]})
    if stage=='contest':
        primary=[groups[m+'_full'] for m in ['masked','aware']]
        positive=sum(x['initial_hit'] for x in primary)
        groups['gate']=bool(positive and sum(x['revision'] for x in primary)>=18 and
            sum(x['retained'] for x in primary)>=.95*positive and
            all(groups[m+'_full']['success']>groups[m+'_baseline']['success'] for m in ('masked','aware'))
            and all(x['generated'] and x['draft_eligible'] and (not x['submitted'] or x['eligible']) for x in rows))
    save(D/(stage+'-12-21.json'),groups)
    return groups
if __name__=='__main__':
    stage=sys.argv[1];arms=sys.argv[2].split(',')
    with ThreadPoolExecutor(int(sys.argv[3])) as pool:list(pool.map(lambda k:judge(k,arms),plan[stage]))
    print(summarize(stage,arms))
