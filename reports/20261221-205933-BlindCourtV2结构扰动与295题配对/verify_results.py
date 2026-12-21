"""Recompute exact paired contrasts; ignore all task outputs outside the registered cohort."""
from summarize import *
import os,sys,hashlib,subprocess,random
from collections import Counter
def contrast(sample,control):
    a=[r['scores']['full']['code']['strict'] for r in sample]
    b=[r['scores'][control]['code']['strict'] for r in sample]
    w=sum(x and not y for x,y in zip(a,b));l=sum(y and not x for x,y in zip(a,b))
    clusters=Counter()
    for t,x,y in zip(sample,a,b):clusters[t['repo']]+=int(x)-int(y)
    # Exact flip of all task differences in a repository as a unit
    hist=Counter({0:1})
    for diff in clusters.values():
        nxt=Counter()
        for x,n in hist.items():
            nxt[x+diff]+=n;nxt[x-diff]+=n
        hist=nxt
    return dict(n=len(a),repos=len(clusters),full=sum(a),other=sum(b),wins=w,loss=l,tie=len(a)-w-l,p=exact(w,l),cluster_p=sum(n for x,n in hist.items() if abs(x)>=abs(w-l))/sum(hist.values()))
def generate(pairs):
    scores=summary(pairs)
    for name,row in scores.items():
        side,arm=name.split('_',1)
        sample=[p for p in pairs if p['dataset']==side and arm in p['scores']]
        group=[p['scores'][arm] for p in sample]
        for key in ('seconds','request_seconds','injections','diagnostic','original_cases','fallback'):
            row[key]=sum(v[key] for v in group)
        row.update(draft_strict=sum(v['draft']['strict'] for v in group),gain=sum(v['code']['strict'] and not v['draft']['strict'] for v in group),lost=sum(not v['code']['strict'] and v['draft']['strict'] for v in group),with_edits=sum(v['accepted']>0 for v in group),injected=sum(v['injections']>0 for v in group),labels=dict(Counter(y for v in group for y in v['labels'])),empty=sum(v['code'].get('empty',False) for v in group),errors=dict(Counter(y for v in group for y in v['errors'])))
    results={}
    for side in ['SG','TE']:
        for arm in ['codex','blackbox','no_matrix','no_runtime','no_ledger']:
            sample=[r for r in pairs if r['dataset']==side and arm in r['scores']]
            if sample:results[side+'_'+arm]=contrast(sample,arm)
    return dict(overall=scores,contrast=results)
def verify(pairs):
    cohort=read(D/'cohort.json')
    assert len({r['id'] for r in pairs})==len(pairs)
    for r in pairs:
        assert r['id'] in cohort[r['dataset']]
        assert set(r['scores'])==({'codex','full'}|({'blackbox','no_matrix','no_runtime','no_ledger'} if r['id'] in cohort['extra'] else set()))
        for a,v in r['scores'].items():
            assert 1<=v['calls']<=6
            for k in ['draft','code']:
                z=v[k]
                assert bool(z['strict'])==(bool(z['eligible'] and z['clean'] and z['hit'] and not z.get('cross')))
                if r['dataset']=='TE':assert bool(z.get('f2p'))==z['hit']
            if (D/'.runs').exists():
                version=read(D/'.runs'/r['id']/a/'frozen.json')
                assert v['sha']==hashlib.sha256(version['code'].encode()).hexdigest()
    print('pairs',len(pairs),'arm scores',sum(len(p['scores']) for p in pairs))
if __name__=='__main__':
    subprocess.run(['sha256sum','--quiet','-c','冻结清单-12-21.txt'],cwd=D,check=True)
    pairs=read(D/'配对评分-12-21.json')
    verify(pairs)
    output=D/'复算统计-12-21.json'
    result=generate(pairs)
    if '--write' in sys.argv:output.write_text(json.dumps(result,ensure_ascii=False,indent=2,sort_keys=True)+'\n')
    else:assert result==read(output)
    print(json.dumps(result['contrast']))
