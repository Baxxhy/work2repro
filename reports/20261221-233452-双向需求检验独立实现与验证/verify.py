"""Check published evidence offline without executing generated Python."""
import ast
from collections import Counter
import hashlib
from pathlib import Path
import sys
from model import save
from report import get, grade

if '--export' in sys.argv:
    audits = {}
    for k in get('交付哈希-12-21.json'):
        d = Path('.runs',k)
        a = get(d/'full/audit.json')
        audits[k] = dict(cases=[{key:c[key] for key in ('input','observe','rule','alternative','type')}
                                for c in a['cases']],
                         examples=[{key:w[key] for key in ('i','value','verdict','actual')} for w in a['after']],
                         differences=a['differences'], updated=a['updated'],
                         calls={arm:[{x:get(d/arm/f'{n}.json')[x] for x in ('seconds','hash')}
                                     for n in range(1,5)] for arm in ('self','full')})
    save('规则与判定-12-21.json',audits)

audits=get('规则与判定-12-21.json')
tests=get('冻结测试-12-21.json')
scores=get('逐版本结果-12-21.json')
observations=get('观测回放-12-21.json')
hashes=get('交付哈希-12-21.json')
assert set(tests)==set(scores)==set(observations)==set(audits)==set(hashes)
total=Counter()
for k,s in scores.items():
    sg='__' in k
    ag=audits[k]
    mm=s['metrics']
    for tag,src in tests[k].items():
        assert hashlib.sha256(src.encode()).hexdigest()==hashes[k][tag]==s['sha'][tag]
        if src:ast.parse(src)
    assert mm['cases']==len(ag['cases'])
    assert mm['solved']==sum(r['solved'] for r in ag['differences'])
    assert mm['corrections']==len(ag['updated'])
    assert mm['after_errors']==sum(e['actual'] not in ('unknown',e['verdict']) for e in ag['examples'])
    for arm in ('self','full'):
        assert len(ag['calls'][arm])==mm[arm+'_calls']==4
    # Reconcile the extra diagnostic with the actual scoring runs.
    arms=['full_final','self_final']
    grades=[grade(k,s['results'][a]) for a in arms]
    for a in arms:
        total[a+'_nonempty']+=int(bool(tests[k][a]))
        for version,key in [('reference','gold' if sg else 'head'),('fault',k.rsplit('_',1)[1] if sg else 'base')]:
            orig=s['results'][a][key]['tests']
            for i,m in observations[k][version][a].items():
                if not orig or i=='setup':continue
                assert m.get('ok',False)==(orig[i if sg else 'test_case_'+i] in ('pass','passed')),(k,a,i)
    if all(g['eligible'] for g in grades):
        total['both_eligible']+=1
        for a,g in zip(arms,grades):
            total[a+'_strict_in_common']+=g['strict']
    r=observations[k]['reference']['full_final']
    f=observations[k]['fault']['full_final']
    assert all(len(v['value'])<200 for o in (r,f) for v in o.values() if isinstance(v,dict) and 'value' in v)
    if not grades[0]['clean']:label='reference_not_clean_or_unavailable'
    elif r==f:label='clean_same_observation'
    elif any('error' in w for w in f.values()):label='fault_exception'
    else:label='clean_changed_observation'
    total[label]+=1
    if label=='clean_changed_observation':
        for i in r:
            if r[i]==f[i]:continue
            for obs,outcome in [(r,'allow'),(f,'reject')]:
                assert any(w['i']==int(i) and repr(w['value'])==obs[i]['value'] and w['verdict']==outcome==w['actual'] for w in ag['examples'])
    print(k,label)
print(dict(total))
