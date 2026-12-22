"""Post hoc diagnostic only, never returns to any agent."""
from probe_audit import *
from relations import *
def replay(k,a):
    p=Path('.missing',k,a)
    if (p/'diagnosis.json').exists():return
    src=seed(k,'B0' if a=='D2' else 'D1').read_text()
    e=Repo(k,p)
    try:
        materialize(e,src)
        put(e,'options.json',json.dumps(dict(entries=data[k]['entries'],sg=False)))
        code=Path('observe.py').read_text()
        code=code[:code.index('    with open(os.devnull')]+ '    run()\n'+code[code.index('except BaseException as e:errors[case]'):]
        put(e,'observe.py',code)
        save(p/'diagnosis.json',e.raw('python /tmp/observe.py'))
    finally:e.cleanup()
if __name__=='__main__':
    for k in keys[20:]:
        for a in ('D1','D2','Full'):
            if not Path('.runs',k,a,'before.json').exists() or inspect(k,a)['reason']!='no case report':continue
            replay(k,a)
            o=read(Path('.missing',k,a,'diagnosis.json'))['output']
            print(k,a,[s[-140:] for s in o.splitlines() if s.startswith('E ') or 'Error:' in s or 'no tests ran' in s][:3])
