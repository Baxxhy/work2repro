"""Finalize exhausted transports at last tool snapshot, independent of score."""
from method import *
import ast
def finish(k,a):
    p=Path('.runs',k,a)
    if (p/'done.json').exists():return
    pre=read(p/'inherit.json') if (p/'inherit.json').exists() else {}
    prior=pre.get('stats',{})
    requests=sorted(p.glob('calls/*/request.json'),key=lambda f:int(f.parent.name))
    broken=[f for f in requests if not f.with_name('result.json').exists()]
    if not broken or len(broken)>1:return
    files=sorted(p.glob('tools/*/test.py'),key=lambda f:int(f.parent.name))
    if files:src=files[-1].read_text()
    elif pre:src=(p.parent/pre['parent']/'tools'/str(pre['tools'])/'test.py').read_text()
    else:
        print(k,a,'no draft, transport before generation');return
    elapsed=prior.get('elapsed',0)+read(broken[0])['time']-read(requests[0])['time']+220
    tokens=prior.get('tokens',0)+sum(read(f)['tokens'] for f in p.glob('calls/*/result.json'))
    (p/'final.py').write_text(src)
    save(p/'done.json',dict(steps=prior.get('steps',0)+len(requests),tokens=tokens,elapsed=elapsed,wall=elapsed,status='TransportTimeout',tools=len(files),sha=hashlib.sha256(src.encode()).hexdigest(),missing=1))
    print(k,a,'last file frozen')
if __name__=='__main__':
    for line in Path('method.log').read_text().splitlines():
        if line.startswith('ERROR ('):finish(*ast.literal_eval(line[6:]))
