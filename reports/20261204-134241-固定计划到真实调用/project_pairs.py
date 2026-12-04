"""Two-factor projection of frozen split_before plan 3, fixed integer predicate."""
import itertools,json,os,subprocess,sys
from pathlib import Path
p=Path(__file__).resolve().parent
plan=json.loads((p/'plans/split_before-3.json').read_text())
levels={factor['name']:factor['levels'] for factor in plan['factors']}
assert any(level['definition']=='item == 0' for level in levels['pred'])
if sys.argv[1]=='child':
    from more_itertools import split_before
    out=[]
    for seq,limit in itertools.product(levels['iterable'],levels['maxsplit']):
        kw={} if limit['value'] is None else {'maxsplit':limit['value']}
        result=list(split_before(seq['value'],lambda x:x==0,**kw))
        out.append(dict(items=seq['value'],limit=limit['value'],result=result))
    print(json.dumps(out));sys.exit()
base=Path(sys.argv[1])
runs={}
for side in ('before','after'):
    env=dict(os.environ,PYTHONPATH=str(base/'split_before'/side))
    runs[side]=json.loads(subprocess.check_output([sys.executable,__file__,'child'],env=env,text=True))
changes=[dict(items=a['items'],limit=a['limit'],before=a['result'],after=b['result']) for a,b in zip(runs['before'],runs['after']) if a!=b]
print(len(runs['before']),changes)
(p/'projection.json').write_text(json.dumps(dict(runs=runs,changes=changes),indent=2))
