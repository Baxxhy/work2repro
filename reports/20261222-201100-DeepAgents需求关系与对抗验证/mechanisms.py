"""Evidence without publishing source, test values, prompts or stacks."""
from summary import *
def data(a,k):
 f=Path('.probes',a,k,'result.json')
 return read(f) if f.exists() else {}
def observations(d):
 return [r for r in d.get('original',{}).get('calls',[]) if r['item']]
def counts():
 rows=[];pairs=[];events=[];cost=[]
 for k in keys:
    seed=data('Seed_B1',k)
    plan=seed['plan'];points=plan.get('points',[])
    matrix=plan.get('matrix',[])
    for i,row in enumerate(matrix):
        for j,verdict in enumerate(row):
            pairs.append(dict(**meta(k,'Seed_B1'),input_index=i,answer_index=j,allowed=verdict,anchored=plan['anchored']))
    for stage in ['.laws','.reader']:
        p=Path(stage,k)
        requests=list(p.glob('calls/*/request.json'))
        u=collections.Counter()
        for f in p.glob('calls/*/result.json'):u.update(read(f)['usage'])
        cost.append(dict(**meta(k,stage),requests=len(requests),seconds=round(sum(read(f)['seconds'] for f in p.glob('calls/*/result.json')),2),tokens=u['input_tokens']+u['output_tokens'],cache=u['cached_input_tokens']))
    for a in arms:
        d=data(a,k)
        if not d:continue
        obs=observations(d)
        calls=d['original'].get('calls',[])
        checks=d['checks'];ok=[c for c in checks if c['after'] in ('pass','reject')]
        for c in checks:
            r=calls[c['at']]
            events.append(dict(**meta(k,a),at=c['at'],case_hash=hashlib.sha256(c['item'].encode()).hexdigest(),input_hash=hashlib.sha256(r['input'].encode()).hexdigest(),kind=c['side'],source='alt' if r[c['side']]['source']=='alternative' else 'point',before=c['before'],after=c['after'],signal=c['flag']))
        commands=[read(f)['cmd'] for f in directory(a,k).glob('exec/*/event.json')]
        def exact_inputs(records):
            return {r['input'] for r in records if len(r['input'])<260 and ' at 0x' not in r['input']}
        expected={t['args'] for t in points if t.get('supported') and 'observed' in t}
        orig=exact_inputs(observations(seed));cur=exact_inputs(obs)
        rows.append(dict(**meta(k,a),anchored=int(bool(plan.get('anchored'))),points=len(points),bound=sum('observed' in t for t in points),known=len(matrix),distinct=sum(v is False for row in matrix for v in row),compatible=sum(v is True and i!=j for i,row in enumerate(matrix) for j,v in enumerate(row)),calls=len(obs),exact_match=len(expected&cur),new_match=len((cur-orig)&expected),attempts=len(checks),replayed=len(ok),wrong=sum(c['side']=='bad' for c in ok),allowed=sum(c['side']=='good' for c in ok),weak=sum(c['flag']=='weak?' for c in ok),strict_flag=sum(c['flag']=='strict?' for c in ok),manual_plan=int(any(re.search(r'python[3.0-9]* +/tmp/relations.py +plan',q) for q in commands)),manual_audit=int(any('python /tmp/audit_again.py' in q for q in commands)),reason='plan_error' if 'reason' in plan else 'replay_error' if 'reason' in d['original'] else 'no_matching_call' if not obs else 'no_verdict' if not checks else 'unconfirmed' if not ok else 'replayed'))
 for name,rr in [('activation',rows),('relations',pairs),('substitutions',events),('extra_cost',cost)]:
    if rr:dump(name,rr)
 for b in ['SG','TE']:
    for a in arms:
        z=[r for r in rows if r['bench']==b and r['arm']==a]
        if not z:continue
        print(b,a,len(z),' '.join(x+'='+str(sum(r[x]>0 for r in z)) for x in 'anchored bound known distinct compatible calls exact_match new_match attempts replayed weak strict_flag manual_plan manual_audit'.split()))
if __name__=='__main__':counts()
