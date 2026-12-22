"""Offline paired comparisons from the sanitized version outcomes."""
from plan import read
import math,csv,collections
def exact(w,l):
    n=w+l
    return min(1,2*sum(math.comb(n,i) for i in range(min(w,l)+1))/2**n)
def metric(k,d,arm):
    sg=d['bench']=='SG'
    a=dict(d['arms'][arm])
    vs=a.pop('versions')
    ref,alt,ok=('gold',k.rsplit('_',1)[-1],'pass') if sg else ('head','base','passed')
    g,t=vs[ref]['tests'],vs[alt]['tests']
    eligible=bool(g) and all(set(v['tests'])==set(g) and not v['collection_error'] for v in vs.values())
    clean=bool(g) and not vs[ref]['collection_error'] and all(x==ok for x in g.values())
    hit=sum(x==ok and (t.get(n) not in (None,ok) if sg else t.get(n)=='failed') for n,x in g.items())
    spill=any(x!=ok for v,z in vs.items() if v not in [ref,alt] for x in z['tests'].values())
    return dict(key=k,repo=d['repo'],bench=d['bench'],arm='A'+arm,strict=bool(eligible and clean and hit and not spill),hit=bool(hit),flips=hit,clean=clean,eligible=eligible,spill=spill,n=len(g),**a)
def write(name,rows):
    with open(name+'-12-22.csv','w',encoding='utf-8-sig') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator='\n')
        w.writeheader();w.writerows(rows)
if __name__=='__main__':
    data=read('版本与机制-12-22.json')
    assert len(data)==40
    cases=[];stats=[];pairs=[]
    for dataset in ['SG','TE']:
        ids=[k for k in data if data[k]['bench']==dataset]
        assert len(ids)==20
        print(dataset,collections.Counter(data[k]['repo'] for k in ids))
        runs={}
        for arm in ['00','10','01','11','seed0','seed1']:
            rows=[metric(k,data[k],arm) for k in ids]
            runs[arm]=rows
            cases+=rows
            s=dict(bench=dataset,arm='A'+arm)
            for col in 'strict hit clean eligible spill n flips calls tokens seconds search tools pairs same instrumented obs edited check cross escaped positive rejected alt'.split():
                s[col]=round(sum(x[col] for x in rows),2)
                if col in 'n pairs same obs check cross escaped positive rejected alt'.split():s[col+'_tasks']=sum(bool(x[col]) for x in rows)
            stats.append(s)
            print(arm,*(s[c] for c in ['strict','hit','clean','eligible','n','obs_tasks','check_tasks','cross_tasks','edited']))
        for a,b in [('11','00'),('10','00'),('11','01'),('01','00'),('11','10'),('seed1','seed0'),('00','seed0'),('01','seed0'),('10','seed1'),('11','seed1')]:
            delta=[int(x['strict'])-int(y['strict']) for x,y in zip(runs[a],runs[b])]
            w,l=delta.count(1),delta.count(-1)
            pairs.append(dict(bench=dataset,new='A'+a,old='A'+b,w=w,tie=delta.count(0),loss=l,p=exact(w,l)))
            print(a,b,w,20-w-l,l,exact(w,l))
    write('逐题结果',cases);write('汇总',stats);write('配对检验',pairs)
