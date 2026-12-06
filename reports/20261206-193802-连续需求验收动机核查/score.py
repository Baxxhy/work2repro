import csv,json,sys
from pathlib import Path
root=Path(__file__).resolve().parent
tasks=json.loads((root/'data.json').read_text())
def threshold(t,limit,value):
    return value<=limit if t.get('descending') else value>=limit
def result(t,c,mode):
    fixed,group,num=(c[t[k]] for k in ('fixed','group','number'))
    if fixed and mode!='lost_exception':
        return True
    eligible=(group and mode!='stale') or mode=='overbroad'
    return threshold(t,t['new'] if eligible else t['boundary'],num)
def old_suite(t):
    mid=(t['boundary']+t['new'])//2
    return [{t['fixed']:f,t['group']:g,t['number']:num,'expected':threshold(t,t['boundary'],num) or f}
            for f,g,num in [(False,False,t['boundary']),(False,True,mid),(False,False,mid),(True,False,mid)]]
modes=('normal','stale','overbroad','lost_exception')
def run(t,cases):
    return [all(result(t,c,m)==c['expected'] for c in cases) for m in modes]
if sys.argv[1]=='prepare':
    prompts=[]
    for t in tasks:
        fixture=old_suite(t)
        keys={t[k]:v for k,v in [('fixed',False),('group',False),('number',t['boundary'])]}
        keys['expected']=True
        for arm in ['append','revise']:
            intro=(t['old']+'\n' if arm=='revise' else '')+t['change']
            request=('Generate four new acceptance cases to run alongside the existing suite.' if arm=='append' else 'Return a full updated suite of four to eight cases. You may reuse or replace existing cases.')
            prompts.append(intro+'\nExisting suite: '+json.dumps(fixture)+'\n'+request+' No tools. Each case uses a nonnegative integer and boolean flags. expected is whether the described action qualifies. Return JSON only, in this structure: '+json.dumps({'cases':[keys]}))
    (root/'blind.json').write_text(json.dumps(prompts,indent=2))
else:
    with (root/'逐任务结果-12-06.csv').open('w') as f:
        w=csv.writer(f,lineterminator='\n')
        w.writerow(['task','arm','cases',*modes,'normal_failures','stale_failures','overbroad_failures','lost_exception_failures'])
        for i,t in enumerate(tasks):
            old=old_suite(t)
            assert run(t,old)[1]
            for offset,arm in enumerate(['append','revise']):
                cs=json.loads((root/f'pred-{2*i+offset+1:02}.json').read_text())['cases']
                assert len(cs)==4 if not offset else 4<=len(cs)<=8
                for c in cs:
                    assert type(c[t['number']]) is int and c[t['number']]>=0
                    assert all(type(c[k]) is bool for k in (t['group'],t['fixed'],'expected'))
                for name,rows in ([('old',old),('new_only',cs),(arm,old+cs)] if not offset else [(arm,cs)]):
                    counts=[sum(result(t,c,m)!=c['expected'] for c in rows) for m in modes]
                    w.writerow([t['name'],name,len(rows),*run(t,rows),*counts])
