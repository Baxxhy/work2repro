from quick import *
from score import sg_metrics,te_metrics
import csv
def assess(k):
    m='masked' if sg(k) else 'aware'
    f=path(k)/(m+'-pair.json')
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
            old=f.with_name(m+"-second.json")
            if old.with_suffix('.grade').exists() and read(old)[tag]==a[tag]:
                grade[tag]=read(old.with_suffix('.grade'))[tag]
                src_raw=old.with_suffix('.'+tag+'.raw')
                if src_raw.exists():save(f.with_suffix('.'+tag+'.raw'),read(src_raw))
                continue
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
    def fails(tag):
        if sg(k):return -1
        if tag=='code' and a['draft']==a['code']:tag='draft'
        return sum(x[0]!='pass' for x in read(f.with_suffix('.'+tag+'.raw'))['head']['result']['items'].values())
    return dict(task=k,group='control' if k in keys[:4] else 'diagnostic' if k==keys[-1] else 'failure',
        old_head_fail=fails('draft'),head_fail=fails('code'),old_nodes=len(d.get('f2p',[])),kept_nodes=len(set(d.get('f2p',[]))&set(c.get('f2p',[]))),
        explored=len(a['verification']['quarantine']),repo=db[k]['repo'],mode=m,delivered=int(bool(a['code'].strip())),delivery=y['delivery'],calls=len(a['events']),steps=y['steps_taken'],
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
    with open('双向核验十题与补验-12-21.csv','w',encoding='utf-8-sig',newline='') as fp:
        out=csv.DictWriter(fp,fieldnames=rows[0],lineterminator='\n');out.writeheader();out.writerows(rows)
    assert all(r['old_strict'] for r in rows[:4])
    assert not any(r['old_strict'] for r in rows[4:10])
    gate=dict(retained=sum(r['strict'] for r in rows[:4]),recovered=sum(r['strict'] for r in rows[4:10]))
    gate['probed']=sum(bool(r['yes']+r['no'])for r in rows[4:10])
    gate['kept']=sum(r['kept_nodes'] for r in rows[:10])
    gate['go']=gate['retained']==4 and gate['recovered']>=2 and gate['probed']>=3 and gate['kept']==12
    save(D/'双向核验准入结果-12-21.json',gate)
    print(gate)
