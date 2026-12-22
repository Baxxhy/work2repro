from pathlib import Path
import sys,json,collections
root=Path('.runs',sys.argv[1])
print(len(list(root.glob('*/done.json'))),'done',len(list(root.glob('*/final.py'))),'final')
c=collections.Counter();b=collections.Counter()
for p in sorted(root.iterdir()):
    events=[json.loads(l) for l in (p/'events.jsonl').read_text().splitlines()] if (p/'events.jsonl').exists() else []
    tools=[e['name'] for e in events if e['kind']=='start']
    c.update(tools)
    if len(sys.argv)>2 or len(list(root.iterdir()))<6:print(p.name[-16:],len(list(p.glob('calls/*'))),tools[-7:])
    for f in p.glob('calls/*/events.jsonl'):
        b.update(e['item']['type'] for e in map(json.loads,f.read_text().splitlines()) if e.get('type')=='item.completed')
print(c,b)
