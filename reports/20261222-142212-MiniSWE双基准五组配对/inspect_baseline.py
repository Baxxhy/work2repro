from results import *
import ast,re
def digest(k):
    p=Path('.runs',k,'B0')
    files=sorted(p.glob('tools/*/event.json'),key=lambda f:int(f.parent.name))
    trace=[read(f) for f in files]
    final=p/'final.py'
    if not final.exists() or not Path('.score',k,'B0.json').exists():return
    code=final.read_text()
    steps=[x['command'] for x in trace]
    v=read(Path('.score',k,'B0.json'))['versions']
    g=v['gold' if '__' in k else 'head']
    m=cases(k,'B0',v)
    prev=cases(k,'draft',read(Path('.score',k,'draftB0.json'))['versions'])
    issues=g.get('error') or g.get('errors') or ''
    label=k.split('.')[0]+'_'+k.split('_')[-1] if '__' in k else k
    print(label, ''.join(str(m[c]) for c in ('strict','clean','hit','entry')),str(m['passed'])+'/'+str(m['tests']),str(issues)[:122], 'draft',prev['strict'],prev['hit'])
    print(' '.join(t.strip().splitlines()[0][:35] for t in steps)[:300])
    print(' '.join(t.strip() for t in code.splitlines() if 'assert ' in t or 'raises(' in t)[:190])
if __name__=='__main__':
    for k in keys[int(sys.argv[1]):int(sys.argv[2])]:digest(k)
