"""Rejoin three archived conditions. No generation or regrading."""
import csv
import json
from pathlib import Path
from collections import Counter
import z3

D = Path(__file__).resolve().parent


def read(name):
    p, = D.parent.glob(name)
    if p.suffix == '.json':
        return json.loads(p.read_text())
    with p.open(encoding='utf-8-sig') as f:
        return list(csv.DictReader(f))


def save(name, rows):
    with (D/name).open('w', encoding='utf-8-sig', newline='') as f:
        w = csv.DictWriter(f, fieldnames=rows[0], lineterminator='\n')
        w.writeheader()
        w.writerows(rows)


def paired():
    h=read('20261214-103831-*/逐题核验.csv')
    b=read('20261214-125442-*/配对核验.csv')
    bb={r['key']:r for r in b}
    assert len(b)==len(h)==len(bb)==len({r['id'] for r in h})==100
    assert len({r['repo'] for r in h})==13
    rows=[]
    for r in h:
        p=bb[r['id']]
        assert p['project']==r['repo']
        for field in ['sound','det','gold','cross']:
            assert int(p['a_'+field])==int(r['h_'+field]=='True')
        assert not r['test_sha256'] or r['test_sha256']==p['a_sha256']
        rows.append(dict(规格=r['id'],项目=r['repo'],旧标号=r['n'],首要线索=r['group'],
                    直出=p['baseline'],消歧=p['trial'],可见达标=int(r['v_sound']=='True'),
                    直出覆盖=r['h_hit'],消歧覆盖=p['b_hit'],分歧=p['difference'],
                    直出入口=p['a_target'],消歧入口=p['b_target']))
    save('逐规格配对-12-20.csv',rows)
    for field in ['首要线索','项目']:
        stats=[]
        for label in sorted(set(r[field] for r in rows)):
            a=[r for r in rows if r[field]==label]
            count=Counter(r['消歧'] for r in a)
            stats.append({field:label,'条数':len(a),'项目数':len({r['项目'] for r in a}),
                          '直出达标':sum(r['直出']=='S' for r in a),
                          '可见达标':sum(r['可见达标'] for r in a),
                          '消歧达标':count['S'],'消歧漏检':count['-'],'消歧误报':count['F'],
                          '消歧控制触发但有效':count['C'],'消歧不可评分':count['B'],
                          '两组改动行覆盖均为一':sum(r['直出覆盖']==r['消歧覆盖']=='1.0' for r in a)})
        save(field+'-12-20.csv',stats)
    focus=[r for r in rows if r['首要线索'] in ('输入','观测')]
    print('输入及观测',len(focus),Counter(r['项目'] for r in focus),Counter(r['消歧'] for r in focus))
    print('直出和消歧均全部命中改动行',[(r['旧标号'],r['消歧']) for r in focus if r['直出覆盖']==r['消歧覆盖']=='1.0'])
    print('消歧实际应用数',sum(int(bb[r['规格']]['applied']) for r in focus))
    print('入口分布',Counter(r['项目'] for r in rows if r['首要线索']=='入口'))
    print('分歧对照',Counter((r['直出']=='S',r['消歧']=='S') for r in rows if r['分歧']=='1'))
    gate=read('20261209-172744-*/冒烟配对结果.json')
    assert len(gate['cases'])==24 and sum(c['checked'] for c in gate['cases'])==0
    assert all(c['before']==c['after'] and not c['modified'] for c in gate['cases'])
    print('旧门控',gate['scores']['all'])


def sat(*clauses):
    s=z3.Solver()
    s.add(*clauses)
    verdict=s.check()
    assert verdict!=z3.unknown
    return str(verdict)


def hooks():
    # Conditional n39 model only. All outputs are dicts. Extra names unconstrained.
    good,bad,extra_g,extra_b=z3.Bools('good_has_custom bad_has_custom extra_g extra_b')
    # For any in-scope outputs, good has custom and bad does not.
    allowed,violation=good,z3.Not(bad)
    assert sat(allowed)==sat(violation)=='sat'
    rows=[]
    for name,obs,accept_g,accept_b in [
        ('仅检查字典',z3.BoolVal(True),True,True),
        ('非空',z3.Or(good,extra_g)==z3.Or(bad,extra_b),z3.Or(good,extra_g),z3.Or(bad,extra_b)),
        ('只允许指定键',z3.And(good==bad,extra_g==extra_b),z3.And(good,z3.Not(extra_g)),z3.And(bad,z3.Not(extra_b))),
        ('包含指定键',good==bad,good,bad)]:
        rows.append(dict(检查=name,同观测冲突=sat(allowed,violation,obs),
                         存在误拒=sat(allowed,z3.Not(accept_g)),存在漏检=sat(violation,accept_b)))
    save('条件化断言核验-12-20.csv',rows)
    print('Hatch 有限模型', rows)


if __name__=='__main__':
    paired()
    hooks()
