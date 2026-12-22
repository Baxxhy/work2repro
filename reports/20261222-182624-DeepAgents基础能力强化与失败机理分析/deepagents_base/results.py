from plan import read,Path
import csv,hashlib,math,collections,json,sys
keys=Path('sample.txt').read_text().split()
catalog=read('清单-12-22.json')
def write(name,rows):
    p=Path(name+'-12-22.csv')
    with p.open('w',encoding='utf-8-sig') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator='\n')
        w.writeheader();w.writerows(rows)
def exact(w,l):
    n=w+l
    return min(1.,sum(math.comb(n,i) for i in range(min(w,l)+1))*2/2**n)
def cases(k,a,v):
    sg='__' in k
    g,b,ok=('gold',k.rsplit('_',1)[-1],'pass') if sg else ('head','base','passed')
    ref,other=v[g]['tests'],v[b]['tests']
    valid=bool(ref) and all(set(r['tests'])==set(ref) and r.get('rc',0) in [0,1] for r in v.values())
    clean=bool(ref) and all(r==ok for r in ref.values()) and not v[g].get('rc')
    names=set(ref)|set(other)
    hit={n for n in names if ref.get(n)==ok and (other.get(n) not in (None,ok) if sg else other.get(n)=='failed')}
    spill=any(any(t!=ok for t in x['tests'].values()) for key,x in v.items() if key not in (g,b))
    tr=collections.Counter((other.get(n),ref.get(n)) for n in names)
    ent=len(v[g].get('trace',{}))
    return dict(task=k,repo=catalog[k]['repo'],bench='SG' if sg else 'TE',arm=a,strict=int(valid and clean and bool(hit) and not spill),clean=int(clean),hit=int(bool(hit)),spill=int(spill),pair=int(valid),collected=int(bool(ref)),tests=len(ref),passed=sum(t==ok for t in ref.values()),hits=len(hit),entry=int(ent>0),reached=ent,entries=len(catalog[k]['entries']),pp=tr['passed','passed'],ff=tr['failed','failed'],fp=tr['failed','passed'],pf=tr['passed','failed'],skip=sum('skipped' in row for row in tr.elements()),error=sum('error' in row or None in row for row in tr.elements()),collect_error=int(any(t.get('rc',0)>1 or t.get('error') for t in (v[g],v[b]))))
def report(archive,label):
    rows=[];summ=[];pairs=[]
    tags=list(archive[keys[0]])
    for bench,ids in [('SG',keys[:20]),('TE',keys[20:])]:
        parts={}
        for a in tags:
            items=[]
            for k in ids:
                x=archive[k][a]
                item=cases(k,a,x['versions'])
                item.update(x['usage'])
                items.append(item)
            rows+=items;parts[a]=items
            summ.append(dict(bench=bench,arm=a,n=len(items),**{c:round(sum(r[c] for r in items),2) for c in items[0] if isinstance(items[0][c],(int,float))}))
        for a in tags:
            for b in tags:
                if a==b:continue
                for measure in ['strict','hit','clean']:
                    diffs=[u[measure]-v[measure] for u,v in zip(parts[a],parts[b])]
                    w,l=diffs.count(1),diffs.count(-1)
                    pairs.append(dict(bench=bench,arm=a,vs=b,metric=measure,win=w,tie=len(ids)-w-l,loss=l,net=w-l,delta_pp=100*(w-l)/len(ids),p=exact(w,l)))
    write(label+'逐题',rows);write(label+'统计',summ);write(label+'配对',pairs)
    for s in summ:print(*(s[x] for x in 'bench arm strict clean hit spill pair collected tests passed entry steps tools tokens'.split()))
    return rows
if __name__=='__main__':
    for name in sys.argv[1:]:report(read(name+'判定-12-22.json'),name)
