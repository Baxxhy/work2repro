from pathlib import Path
import csv,math,json,collections
D=Path(__file__).resolve().parent
def read(p):return json.loads(p.read_text())
def exact(w,l):
    n=w+l
    return min(1,2*sum(math.comb(n,x) for x in range(min(w,l)+1))/2**n)
def summary(pairs):
    stats={}
    for side in ['SG','TE']:
        group=[r for r in pairs if r['dataset']==side]
        for arm in sorted({k for r in group for k in r['scores']}):
            sample=[r for r in group if arm in r['scores']]
            rows=[r['scores'][arm] for r in sample]
            wins=sum(r['scores'][arm]['code']['strict'] and not r['scores']['codex']['code']['strict'] for r in sample)
            loss=sum(not r['scores'][arm]['code']['strict'] and r['scores']['codex']['code']['strict'] for r in sample)
            counts={field:sum(r['code'].get(field,0) for r in rows) for field in ('eligible','clean','hit','strict','fp','miss')}
            counts.update(n=len(rows),repos=dict(collections.Counter(r['repo'] for r in sample)),wins=wins,loss=loss,ties=len(rows)-wins-loss,p=exact(wins,loss),
                matrix=sum(r['matrix'] for r in rows),probed=sum(r['probed']>0 for r in rows),cases=sum(r['cases'] for r in rows),
                accepted=sum(r['accepted'] for r in rows),calls=sum(r['calls'] for r in rows)/len(rows),
                initial=sum(len(r['draft'].get('f2p',[])) for r in rows),
                retained=sum(len(set(r['draft'].get('f2p',[]))&set(r['code'].get('f2p',[]))) for r in rows))
            stats[side+'_'+arm]=counts
    return stats
if __name__=='__main__':
    out=D/'配对评分-12-21.json'
    if (D/'.runs').exists():
        db=read(D/'.public.json')
        pairs=[dict(id=f.parent.name,dataset='SG' if '__' in f.parent.name else 'TE',repo=db[f.parent.name]['repo'],scores=read(f)) for f in sorted((D/'.runs').glob('*/paired.json'))]
        out.write_text(json.dumps(pairs,indent=1)+'\n')
    pairs=read(out)
    with (D/'逐题结果-12-21.csv').open('w',newline='') as f:
        w=csv.writer(f,lineterminator='\n')
        w.writerow('id dataset repo arm strict eligible clean hit calls seconds matrix probed cases accepted'.split())
        for p in pairs:
            for a,r in p['scores'].items():
                w.writerow([p['id'],p['dataset'],p['repo'],a]+[r['code'][x] for x in ['strict','eligible','clean','hit']]+[r[x] for x in ['calls','seconds','matrix','probed','cases','accepted']])
    print(json.dumps(summary(pairs),indent=1))
