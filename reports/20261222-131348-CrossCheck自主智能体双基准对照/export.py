"""Strip prompts, predicted values, source snippets, user paths and diagnostic logs."""
from plan import read,Path
from model import save
import hashlib,json
def digest(s):return hashlib.sha256(s.encode()).hexdigest()
def export(k):
    root=Path('.runs',k)
    lock=read(root/'locked.json')
    task=read('.cache/input.json')[k]
    data={'bench':task['benchmark'],'repo':task['repo'],'arms':{}}
    scored=read(Path('.scores',k+'.json'))
    for arm,vs in scored.items():
        d=arm[-1] if arm.startswith('seed') else arm[0]
        parent=root/d
        seed=read(parent/'draft.json')
        p=parent if arm.startswith('seed') else parent/arm[1]
        now=seed if p==parent else read(p/'final.json')
        plan=seed['plan']
        edges=plan.get('transfers (source index, receiver index, answer, relation)',[])
        calls=[read((parent if i<=3 else p)/f'{i}.json') for i in range(1,4 if p==parent else 7)]
        checks=now.get('checked',[])
        versions={v:dict(tests=t['tests'],rc=t.get('rc'),collection_error=bool(t.get('error') or t.get('rc') not in [0,1,None])) for v,t in vs.items()}
        data['arms'][arm]=dict(versions=versions,sha=digest(lock[arm]),calls=len(calls),tokens=sum(c['tokens'] for c in calls),seconds=round(sum(c['seconds'] for c in calls),1),
          search=bool(seed['examples'].get('usage')),tools=len(list(parent.glob('*.tool')))+(len(list(p.glob('*.tool'))) if p!=parent else 0),
          pairs=sum(t[3]=='wrong here' for t in edges),same=sum(t[3]=='same property' for t in edges),
          instrumented='judge(' in seed['code'],obs=len(seed['run'].get('trace',{})),edited=now['code']!=seed['code'],
          check=len(checks),cross=sum(t['role']=='cross' for t in checks),
          escaped=sum(t['role']=='cross' and t['accepted'] for t in checks),
          positive=sum(t['role']!='cross' for t in checks),
          rejected=sum(t['role']!='cross' and not t['accepted'] for t in checks),
          alt=sum(t['role']=='alternative' for t in checks))
    return data
if __name__=='__main__':
    keys=Path('sample.txt').read_text().split()
    save('版本与机制-12-22.json',{k:export(k) for k in keys})
    save('冻结测试-12-22.json',{k:read(Path('.runs',k,'locked.json')) for k in keys})
