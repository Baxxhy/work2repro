import json,sys,collections,time
from pathlib import Path
root=Path('.smoke' if 'smoke' in sys.argv else '.runs')
for side in [True,False]:
    dirs=[f for f in root.glob('*') if ('__' in f.name)==side]
    req=[json.loads(f.read_text()) for t in dirs for f in t.glob('*/request*.json')]
    print('SG' if side else 'TE','tasks',len(dirs),'requests',len(req),'done',sum('answer' in r for r in req),'errors',collections.Counter(r['error'] for r in req if 'error' in r),'delivered',sum(1 for t in dirs for f in t.glob('*/frozen.json')),'paired',sum((t/'paired.json').exists() for t in dirs),'pending_errors',sum(1 for t in dirs for f in t.glob('*.failure') if not (t/'paired.json').exists()))
