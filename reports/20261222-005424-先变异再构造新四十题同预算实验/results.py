"""Offline paired outcomes from the frozen source and case observations. No target execution."""
import csv,hashlib,math,sys
from pathlib import Path
from collections import Counter
from model import save
from plan import read

ARMS=('direct','mutation','z3')

def grade(key,versions,points):
    sg='__' in key
    ref='gold' if sg else 'head'
    alt=key.rsplit('_',1)[1] if sg else 'base'
    a,b=versions[ref],versions[alt]
    ok='pass' if sg else 'passed'
    names=[str(i) if sg else 'test_case_'+str(i) for i in range(len(points))]
    eligible=all(set(r['tests'])==set(names) for r in versions.values())
    clean=all(a['tests'].get(n)==ok for n in names)
    cross=sg and any(any(state!='pass' for state in r['tests'].values())
                     for v,r in versions.items() if v not in (ref,alt))
    rows=[]
    for i,(n,p) in enumerate(zip(names,points)):
        ra=a.get('trace',{}).get(str(i),{})
        rb=b.get('trace',{}).get(str(i),{})
        ca=a['tests'].get(n,'absent')
        cb=b['tests'].get(n,'absent')
        comparable='digest' in ra and 'digest' in rb
        diff=ca==ok and comparable and ra['digest']!=rb['digest']
        def matches(t):
            return (isinstance(p,dict) and bool(p) and all(type(v)==bool and
                t.get('readback',{}).get(k) is v for k,v in p.items()))
        realized=matches(ra) and matches(rb)
        flip=ca==ok and (cb not in ['pass','absent'] if sg else cb=='failed')
        rows.append(dict(point=p,ref=ca,fault=cb,observed=comparable,
                         realized=realized,diff=diff,read_diff=diff and realized,
                         flip=flip,rejected=flip and diff and rb.get('decision') is False,
                         unhandled=flip and 'call_error' in rb))
    counts={s:sum(x[s] for x in rows) for s in ('diff','read_diff','realized','observed','flip','rejected','unhandled')}
    return dict(eligible=eligible,clean=clean,changed_view=bool(counts['diff']),
                checked_view=bool(counts['read_diff']),hit=bool(counts['flip']),cross=cross,
                strict=bool(eligible and clean and counts['flip'] and not cross),
                asserted=bool(eligible and clean and counts['rejected'] and not cross),
                **counts),rows

def collect():
    database=read('.cache/input.json')
    result={}
    for k in Path('sample.txt').read_text().split():
        trials=read(Path('.scores',k+'.json'))
        result[k]=dict(repo=database[k]['repo'],arms={})
        for arm,versions in trials.items():
            result[k]['arms'][arm]={}
            for v,row in versions.items():
                data={name:row.get(name,{}) for name in ['tests','trace']}
                for t in data['trace'].values():t.pop('preview',None)
                if row.get('error'):data['setup']=row['error'].split(':')[0][:55]
                if not row.get('tests') and row.get('errors'):data['setup']='collection'
                result[k]['arms'][arm][v]=data
    save('版本与观测-12-22.json',result)

def paired(rows,a,b,metric):
    deltas=Counter(int(r[a+'_'+metric])-int(r[b+'_'+metric]) for r in rows)
    w,l=deltas[1],deltas[-1]
    p=min(1,2*sum(math.comb(w+l,i) for i in range(min(w,l)+1))/2**(w+l))
    return [w,deltas[0],l,round(p,6)]

def summarize():
    data=read('版本与观测-12-22.json')
    plans=read('输入方案-12-22.json')
    tests=read('冻结测试-12-22.json')
    assert data.keys()==plans.keys()==tests.keys()==set(Path('sample.txt').read_text().split())
    rows=[]
    cases={}
    for k,obj in data.items():
        t=plans[k]
        q=t['requests']
        row=dict(id=k,repo=obj['repo'],dataset='SG' if '__' in k else 'TE',
                 moved=not t['shared'],solved=sum(l['status']=='sat' for l in t['log']),
                 sufficient=sum(l['model_sufficient'] for l in t['log']),
                 altered=sum(l['mutation']!=l['z3'] for l in t['log']))
        cases[k]={}
        for a in ARMS:
            assert hashlib.sha256(tests[k][a].encode()).hexdigest()==t['sha256'][a]
            points=[None if a=='direct' else l[a] for l in t['log']]
            r,detail=grade(k,obj['arms'][a],points)
            cases[k][a]=detail
            assert len(q[a])==4
            r.update(n=len(detail),syntax=int(a in t['syntax']),
                     seconds=round(sum(x['seconds'] for x in q[a]),2))
            row.update({a+'_'+name:int(v) if isinstance(v,bool) else v for name,v in r.items()})
        rows.append(row)
    with open('逐题三组-12-22.csv','w',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator='\n')
        w.writeheader()
        w.writerows(rows)
    save('逐用例对照-12-22.json',cases)
    stats={}
    for bench in ('SG','TE','all'):
        rr=[r for r in rows if r['dataset']==bench or bench=='all']
        s=dict(repos=dict(Counter(r['repo'] for r in rr)),n=len(rr),
               sat=sum(r['solved'] for r in rr),sufficient=sum(r['sufficient'] for r in rr),
               moved=sum(r['moved'] for r in rr),altered=sum(r['altered'] for r in rr),
               common=sum(all(r[a+'_eligible'] for a in ARMS) for r in rr))
        for a in ARMS:
            s[a]={key[len(a)+1:]:round(sum(r[key] for r in rr),2) for key in rr[0] if key.startswith(a+'_')}
        for a,b in [('z3','mutation'),('mutation','direct'),('z3','direct')]:
            s[a+'-'+b]={m:paired(rr,a,b,m) for m in ['changed_view','strict','checked_view','asserted']}
        stats[bench]=s
        print(bench,len(rr),'solver',s['sat'],'moved',s['moved'],'common',s['common'])
        for a in ARMS:print(a,s[a])
        print('Z3 vs mutation',s['z3-mutation'])
    save('汇总与配对检验-12-22.json',stats)

if __name__=='__main__':
    if '--collect' in sys.argv:collect()
    summarize()
