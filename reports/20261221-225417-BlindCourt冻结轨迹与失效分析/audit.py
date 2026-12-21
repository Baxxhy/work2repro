from verify_results import *
import csv
def records(name):
    with (D/(name+'-12-21.csv')).open(encoding='utf-8-sig') as data:
        return [{k:int(v) if v.isdigit() else v for k,v in r.items()} for r in csv.DictReader(data)]
def count(g,*keys):
    return {k:sum(r[k] for r in g) for k in keys}
def split(g,key):
    return dict(Counter(r[key] for r in g))
pairs=read(D/'配对评分-12-21.json')
verify(pairs)
assert generate(pairs)==read(D/'统计结果-12-21.json')
def route(r):
    if not r['eligible']:return 'invalid'
    if not r['clean']:return 'unclean'
    if not r['hit']:return 'clean_miss'
    if r.get('cross'):return 'cross'
    return 'strict'
assert len(records('全部组别'))==sum(len(p['scores']) for p in pairs)
for side in ['SG','TE']:
    print(side)
    data={r['id']:r['scores'] for r in pairs if r['dataset']==side}
    tasks=[r for r in records('逐题轨迹') if r['dataset']==side]
    initial=[r for r in records('初稿逐例') if r['dataset']==side]
    actions=[r for r in records('合入动作') if r['dataset']==side]
    assert len(tasks)==len(data)
    assert len(initial)==sum(t['first_cases'] for t in tasks)
    for t in tasks:
        a=data[t['id']]['full']
        assert (a['draft']['strict'],a['code']['strict'],a['accepted'])==(t['initial'],t['final'],t['edited']+t['added'])
    assert len(actions)==sum(t['added']+t['edited'] for t in tasks)
    print(len(tasks),count(tasks,*list(tasks[0])[3:]))
    for arm in ['full','codex']:
        for stage in ['draft','code']:
            rows=[r[arm][stage] for r in data.values()]
            print(arm,stage,dict(Counter(map(route,rows))),sum(r['hit'] for r in rows),sum(len(r.get('f2p',[])) for r in rows))
    for label,f in [('accepted',lambda r:r['edited']+r['added']),('pair',lambda r:r['pairs']),('complete with pair',lambda r:r['matrix'] and r['pairs']),('fallback',lambda r:r['fallback']),('all Verified',lambda r:r['pure_verified']),('real_edits',lambda r:r['real_edits']),('zero compare',lambda r:not r['comparisons']),('touched',lambda r:r['touched_lock'])]:
        x=[r for r in tasks if f(r)]
        print(label,len(x),count(x,'initial','final','draft_hit','hit','same'),dict(Counter(route(data[r['id']]['full']['draft']) for r in x)))
    print('draft request',split(tasks,'draft_request'))
    print('actions',split(actions,'old'),split(actions,'new'),count(actions,'delivered'))
    print('initial',len(initial),split(initial,'initial_label'),count(initial,'mutants','assertions','other_failed','passes','initial_f2p','final_f2p','complete_x','observed'))
    verified=[i for i in initial if i['initial_label']=='Verified']
    print('verified',len(verified),count(verified,'mutants','assertions','other_failed','passes'),'zero assertions',sum(not i['assertions'] for i in verified))
    print('initial F2P labels',split([i for i in initial if i['initial_f2p']],'initial_label'))
    print('initial Protected exceptions',split([i for i in initial if i['initial_label']=='Protected-F2P'],'internal'))
    print('accepted effects',dict(Counter((r['initial'],r['final']) for r in tasks if r['edited']+r['added'])))
    print('final hit transitions',dict(Counter((r['draft_hit'],r['hit']) for r in tasks)))
    print('by repo',dict(Counter(split(tasks,'repo').values())))
    print('TE added F2P names',sum(len(set(v['full']['code'].get('f2p',[]))-set(v['full']['draft'].get('f2p',[]))) for v in data.values()))
    print('constructor errors in initial verified',count(verified,'init_errors'),sum(bool(i['init_errors']) for i in verified),sum(i['mutants']==i['init_errors'] for i in verified))
    print('matched pairs tasks',sum(t['matched_pairs']>0 for t in tasks))
    truth=[r for r in records('规约真值表核对') if r['dataset']==side]
    assert len(truth)==len(tasks)
    print('truth',Counter((t['opposites'],t['one_flip'],t['paired']) for t in truth),count(truth,'initial_exit_zero','initial_errors'))
    print('unchanged unconfirmed locks',sum(i['initial_label']=='Protected-F2P' and not i['initial_f2p'] and i['same_body'] for i in initial))
    print('single/same name f2p',sum(i['initial_f2p'] and i['final_f2p'] and i['same_body'] for i in initial))
    print('draft F2P to strict',Counter((r['initial'],r['final']) for r in tasks if r['draft_hit']))
    print('changed through quarantine only',sum(not (t['added'] or t['edited'] or t['same'] or t['fallback']) for t in tasks))
