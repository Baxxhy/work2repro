from ioenv import *
import time
ids=read(D/'smoke_ids.json')
assert len(set(ids))==8 and set(ids)<=read(D/'excluded_dev_tasks.json')['directed'].keys()
details=[]
for k in ids:
    folder=D/'.smoke'/k/'full'
    v=read(folder/'frozen.json')
    assert v['calls']<=6 and v['calls']==len(list(folder.glob('request*.json')))
    details.append(dict(id=k,repo=db[k]['repo'],calls=v['calls'],delivery=bool(v['code'].strip()),matrix=v['table']['complete'],
        diagnostic=any(s['label']!='Unknown' for s in v['states'].values()),labels=[s['label'] for s in v['states'].values()],
        injections=sum(s.get('mutations',0) for s in v['states'].values()),edits=v['edits'],fallback=v['fallback']))
for key,n in [('delivery',8),('matrix',7),('diagnostic',6)]:
    number=sum(r[key] for r in details)
    print(key,number)
    assert number>=n
assert all(x['local'] and x['extensions'] for r in read(D/'imports.json') for x in r.values())
assert (D/'native.py').read_bytes()==(D/'blindcourt/native.py').read_bytes()
assert (D/'projection.py').read_bytes()==(D/'blindcourt/projection.py').read_bytes()
sp.run([sys.executable,'check_no_overfit.py'],check=True)
f=D/'冻结清单-12-21.txt'
if f.exists():raise RuntimeError('already frozen')
save(D/'mechanism.json',dict(passed=True,rows=details,freeze_time=time.strftime('%Y-%m-%d %T %Z'),public_hash=hashlib.sha256((D/'.public.json').read_bytes()).hexdigest()))
files=sorted(list(D.glob('*.py'))+list(D.glob('*.sh'))+list((D/'blindcourt').rglob('*.py'))+[D/file for file in ['mechanism.json','cohort.json','smoke_ids.json','historical_pool.json','repositories.json','excluded_dev_tasks.json','imports.json']])
f.write_text(''.join(hashlib.sha256(p.read_bytes()).hexdigest()+'  '+str(p.relative_to(D))+'\n' for p in files))
print('frozen',hashlib.sha256(f.read_bytes()).hexdigest())
