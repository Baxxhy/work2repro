import collections,json
from pathlib import Path
for p in sorted(Path('.runs').glob('*')):
 a=list(p.glob('*/done.json'))
 print(p.name,len(a),'valid',sum(json.load(f.open())['valid'] for f in a),'status',collections.Counter(json.load(f.open())['status'] for f in a),'calls',len(list(p.glob('*/calls/*/result.json'))),'transport',len(list(p.glob('*/calls/*/transport.json'))),'graded',len(list((Path('.scores')/p.name).glob('*.json'))))
