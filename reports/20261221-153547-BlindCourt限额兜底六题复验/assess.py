from quick import *
from score import sg_metrics,te_metrics
import csv
def assess(k):
    m='masked' if sg(k) else 'aware'
    f=path(k)/(m+'-quick.json')
    a=read(f)
    assert a['draft']==draft(k,m)
    src=f.with_suffix('.grade')
    if src.exists() and read(src)['hash']==hashlib.sha256(f.read_bytes()).hexdigest():
        grade=read(src)
    else:
        grade={'hash':hashlib.sha256(f.read_bytes()).hexdigest()}
        for tag in ['draft','code']:
            if tag=='code' and a[tag]==a['draft']:
                grade[tag]=grade['draft'];continue
            if not a[tag]:grade[tag]=dict(eligible=0,strict=0,hit=0);continue
            if sg(k):
                v=remote(k,'score',sg=True,code=a[tag]);result=sg_metrics(v,k)
            else:
                v=te(k,{'result':dict(code=a[tag])},True);result=te_metrics(v,'result')
            save(f.with_suffix('.'+tag+'.raw'),v)
            grade[tag]=result
        save(src,grade)
    d,c=grade['draft'],grade['code']
    vs=[v for v in a['witness_verdicts'] if v['assertion_passed'] is not None]
    y=a['metrics']
    actions=a['audit_trace']
    return dict(task=k,repo=db[k]['repo'],mode=m,delivered=int(bool(a['code'].strip())),delivery=y['delivery'],calls=len(a['events']),steps=y['steps_taken'],
        old_eligible=d['eligible'],old_hit=d['hit'],old_strict=d['strict'],eligible=c['eligible'],hit=c['hit'],strict=c['strict'],
        yes=sum(v['witness_kind']=='y_plus' for v in vs),no=sum(v['witness_kind']=='y_minus' for v in vs),
        flags=sum(bool(v['flagged_issue']) for v in vs),
        edited=int(a['code']!=a['draft'] and any(h['tool']=='edit_test' and h['ok'] for h in actions)),
        effective=int(y['effective_revision']),unverified=len(a['verification']['unverified']),
        residual=len(a['verification']['residuals']),rollback=y['rollback_count'],
        protected=y['protected_f2p_count'],errors=sum('Error:' in h['summary'] and not h['ok'] for h in actions),
        trace=' '.join(h['tool']+('' if h['ok'] else '*') for h in actions))
if __name__=='__main__':
    with ThreadPoolExecutor(5) as t:rows=list(t.map(assess,keys))
    with open('六题复测-12-21.csv','w',encoding='utf-8-sig',newline='') as fp:
        out=csv.DictWriter(fp,fieldnames=rows[0],lineterminator='\n');out.writeheader();out.writerows(rows)
    gate=dict(delivery=all(r['delivered'] and r['strict']>=r['old_strict'] for r in rows),
        budget=sum(r['calls'] for r in rows)<=48 and max(r['steps'] for r in rows)<=8,
        probe=sum(bool(r['yes']+r['no']) for r in rows)>=4,
        edit=any(r['effective'] and r['edited'] and r['eligible'] and r['strict']>=r['old_strict'] and r['hit']>=r['old_hit'] for r in rows))
    save(D/'准入结果-12-21.json',gate)
    print(gate)
