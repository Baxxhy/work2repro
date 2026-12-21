from driver import *
from blindcourt.ledger import *
for k in read('smoke_ids.json'):
    f=D/'.smoke'/k/'full'
    if not (f/'after-fix.events').exists():continue
    v=read(f/'frozen.json')
    save(f/'before-fix.json',v)
    code=next(a for p in sorted(f.glob('request*.json')) if (a:=read(p)['answer'].get('python','')).startswith(('from','import')))
    prefix,cs,observer=decode(code,False)
    r=read(f/'after-fix.events')
    v['draft']=assemble(prefix,cs,False)
    for n,c in cs.items():
        base=r['real']['items'][n]
        ms=[t['items'][n]['status']=='pass' for t in r['mutate'] if t.get('items',{}).get(n,{}).get('injected')]
        v['states'][n]=dict(label=label(base,c,db[k]['text'],v['spec'],False,ms,None),real=base,mutations=len(ms),survived=sum(ms))
    keep={n:c for n,c in cs.items() if v['states'][n]['label'] not in ('Broken-Setup','Unreached-Target','Over-Constrained')}
    v['code']=assemble(prefix,keep or cs,False)
    v['fallback']=not keep
    save(f/'frozen.json',v)
    print([o['label'] for o in v['states'].values()])
