"""Recompute all published totals without credentials, raw prompts, model calls or Docker."""
from pathlib import Path
import csv,json
D=Path(__file__).resolve().parent
plan=json.loads((D/'plan.json').read_text())
assert set(plan['smoke']).isdisjoint(plan['contest'])
assert len(set(plan['full']))==808
assert sum('__' in k for k in plan['full'])==291
for stage,prefix,size in [('smoke','冒烟',6),('contest','对照',30)]:
    def rows(file):
        with (D/file).open(encoding='utf-8-sig') as h:return list(csv.DictReader(h))
    data=rows(stage+'-12-21.csv')
    summary=json.loads((D/(stage+'-12-21.json')).read_text())
    per=rows(prefix+'逐步核验-12-21.csv')
    trace=json.loads((D/(prefix+'决策与评分-12-21.json')).read_text())
    assert len(per)==len(data)==len(trace)==3*size
    assert len(set((r['task'],r['mode'],r['arm']) for r in per))==3*size
    assert set(plan[stage])=={r['task'] for r in data}
    for r,t,g in zip(data,per,trace):
        assert all(r[k]==t[k]==g[k] for k in ['task','mode','arm'])
        assert int(t['calls'])<=plan['max_calls'] and int(t['steps'])<=plan['steps']
        assert int(r['submitted'])==int(t['delivered'])
        assert len(g['steps'])==int(t['steps'])
        for lab,suc,hit,valid in [('draft','initial_success','initial_hit','draft_eligible'),('code','success','hit','eligible')]:
            metrics=g['score'].get(lab,{})
            assert 'error' not in metrics
            for col,field in [(suc,'strict'),(hit,'hit'),(valid,'eligible')]:
                assert int(r[col])==metrics.get(field,0)
            if metrics.get('strict'):assert metrics['clean'] and metrics['hit'] and not metrics.get('cross',0)
        if not int(r['submitted']):assert not int(r['success']) and not int(r['revision'])
    for mode in ['masked','blackbox','aware']:
        for arm in ['baseline','full']:
            s=summary[mode+'_'+arm]
            group=[r for r in data if r['arm']==arm and r['mode']==mode]
            assert s['n']==len(group)==size//2
            for col,val in s.items():
                if col!='n':assert val==sum(int(r[col] or 0) for r in group)
            print(stage,mode,arm,len(group),len(set(r['repo'] for r in group)),s['eligible'],s['success'])
    if stage=='contest':
        main=[r for r in data if r['arm']=='full' and r['mode']!='blackbox']
        assert len(main)==30
        n=sum(int(r['initial_hit']) for r in main)
        gate=bool(n and sum(int(r['revision']) for r in main)>=18 and sum(int(r['retained']) for r in main)>=.95*n
            and all(summary[m+'_full']['success']>summary[m+'_baseline']['success'] for m in ('masked','aware'))
            and all(int(x['generated']) and int(x['draft_eligible']) and (not int(x['submitted']) or int(x['eligible'])) for x in data))
        assert gate==summary['gate']
        print("gate",gate)
print("PASS")
