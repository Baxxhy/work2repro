"""Offline verification from desensitized per-version outcomes and audit counters."""
from pathlib import Path
from collections import Counter
import json,csv,math,hashlib,sys
from model import save

def get(p):return json.loads(Path(p).read_text())

def grade(k, versions):
    sg='__' in k
    clean_ver='gold' if sg else 'head'
    test_ver=k.rsplit('_',1)[1] if sg else 'base'
    ref=versions[clean_ver]['tests']
    alt=versions[test_ver]['tests']
    comparable=bool(ref) and all(v['tests'].keys()==ref.keys() for v in versions.values())
    clean=comparable and all(s in ('passed','pass') for s in ref.values())
    if sg:
        hit=comparable and any(s!='pass' for s in alt.values())
        explicit='reject' in alt.values()
        cross=comparable and any(s!='pass' for name,v in versions.items() if name not in [test_ver,clean_ver] for s in v['tests'].values())
        return dict(eligible=comparable,clean=clean,hit=hit,cross=cross,strict=bool(clean and hit and not cross),
                    assertion_only=bool(clean and explicit and not cross))
    flips=[n for n,s in alt.items() if comparable and s=='failed' and ref[n]=='passed']
    return dict(eligible=comparable,clean=clean,hit=bool(flips),strict=bool(clean and flips),f2p=flips)

def collect():
    items={}
    locked=get('.cache/locked.json')
    for k,tests in locked.items():
        d=Path('.runs',k)
        metrics={}
        for arm in ['full','self']:
            requests=[get(f) for f in (d/arm).glob('[1234].json')]
            metrics[arm+'_calls']=len(requests)
            metrics[arm+'_s']=round(sum(f['seconds'] for f in requests),2)
            assert len(requests)<=4
        a=get(d/'full/audit.json')
        before,after=a['before'],a['after']
        def flags(rows):
            return sum(r['actual'] not in ('unknown',r['verdict']) for r in rows)
        def paired(r):
            return len({w['i'] for w in r if w['actual']=='allow' and w['verdict']=='allow'}&
                       {w['i'] for w in r if w['actual']=='reject' and w['verdict']=='reject'})
        metrics.update(cases=len(a['cases']),solved=sum(v['solved'] for v in a['differences']),
                     different=sum(v['different'] for v in a['differences']),corrections=len(a['updated']),
                     disagreements=len(a['conflicts']),unresolved=len(a['unresolved']),before_errors=flags(before),
                     after_errors=flags(after),before_paired=paired(before),after_paired=paired(after),
                     positives=sum(w['verdict']=='allow' for w in after),negatives=sum(w['verdict']=='reject' for w in after),
                     unknown=sum(w['actual']=='unknown' for w in after),
                     changed=int(tests['full_final']!=tests['full_draft']),status=a['note'],recovered=int(not json.loads(get(d/'full/1.json')['answer'],strict=False)['cases']))
        runs=get(Path('.scores',k+'.json'))
        results={arm:{ver:dict(tests=v['tests']) for ver,v in rr.items()} for arm,rr in runs.items()}
        items[k]=dict(results=results,metrics=metrics,repo=get('.cache/input.json')[k]['repo'],
                     sha={arm:hashlib.sha256(src.encode()).hexdigest() for arm,src in tests.items()})
    save('逐版本结果-12-21.json',items)

def report():
    items=get('逐版本结果-12-21.json')
    hashes=get('交付哈希-12-21.json')
    assert set(items)==set(Path('sample.txt').read_text().split())
    rows=[]
    for k,obj in items.items():
        assert obj['sha']==hashes[k]
        row=dict(benchmark='SG' if '__' in k else 'TE',repo=obj['repo'],id=k)
        for arm,versions in obj['results'].items():
            row.update({arm+'_'+k:int(v) if type(v)==bool else ','.join(v) for k,v in grade(k,versions).items()})
        row.update(obj['metrics'])
        rows.append(row)
    columns=list(dict.fromkeys(k for r in rows for k in r))
    with Path('逐题配对-12-21.csv').open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,columns,lineterminator='\n')
        w.writeheader()
        w.writerows(rows)
    for side in ['SG','TE']:
        r=[x for x in rows if x['benchmark']==side]
        print(side,len(r),'repos',len({x['repo'] for x in r}))
        for a in ['self_draft','self_final','full_draft','full_final']:
            print(a,{k:sum(x.get(a+'_'+k,0) for x in r) for k in ['eligible','clean','hit','strict','assertion_only']})
        n=Counter(x['full_final_strict']-x['self_final_strict'] for x in r)
        w,l=n[1],n[-1]
        print('win tie lose',w,n[0],l,'exact p',min(1,2*sum(math.comb(w+l,i) for i in range(min(w,l)+1))/2**(w+l)))
        print('tasks with both',sum(x['after_paired']>0 for x in r))
        print('totals',{s:sum(x[s] for x in r) for s in obj['metrics'] if s!='status'})
        for x in r:print(x['id'],*[x[a+'_strict'] for a in ['self_draft','self_final','full_draft','full_final']],x['status'])
if __name__=='__main__':
    if '--collect' in sys.argv:collect()
    report()
