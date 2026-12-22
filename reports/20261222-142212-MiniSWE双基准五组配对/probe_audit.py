from results import *
from grader import seed
def inspect(k,a):
    arm='B0' if a=='D2' else 'D1'
    p=Path('.runs',k,a);q=p.parent/arm
    draft=seed(k,arm).read_text()
    plan=read(q/'plan.json') if arm=='D1' else {}
    before=read(p/'before.json') if (p/'before.json').exists() else {}
    t=before.get('trace',{})
    s=Path('.score',k,'draft'+arm+'.json')
    prior=read(s)['versions']['gold' if '__' in k else 'base'] if s.exists() else {}
    entry=int(bool(prior.get('trace')))
    err=t.get('errors',{})
    codes=sorted(set(str(x).split(':')[0] for x in err.values() if ':' in str(x) and str(x).split(':')[0].isidentifier()))
    if not draft.strip():why='empty'
    elif t.get('calls'):why='direct'
    elif codes:why=','.join(codes)
    elif not t.get('outcomes'):why='no case report'
    elif entry:why='scorer entry only'
    else:why='no direct observation'
    return dict(task=k,arm=a,bench=catalog[k]['benchmark'],plan='n/a' if not plan else 'run failed' if plan['run']['returncode'] else 'computed' if plan['relations'] else 'no relation',cases=len(t.get('outcomes',{})),calls=len(t.get('calls',[])),reason=why,ref_entry=entry,ref_cases=len(prior.get('tests',{})),asserts=len(t.get('assertions',[])))
if __name__=='__main__':
    rows=[inspect(k,a) for k in keys for a in ('D1','D2','Full') if Path('.runs',k,a,'before.json').exists()]
    write('观测核验',rows)
    print(collections.Counter((r['arm'],r['bench'],r['reason']) for r in rows))
