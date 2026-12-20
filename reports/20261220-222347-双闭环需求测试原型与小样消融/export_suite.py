"""Export the frozen pytest suite. Does not run it."""
import argparse,json
from pathlib import Path
p=argparse.ArgumentParser()
p.add_argument('task');p.add_argument('arm',choices='Direct Outer Ground Inner Dual Adapter'.split())
args=p.parse_args()
t=args.task
data=json.loads(Path('SG_isolated.json' if t.startswith('test_') else 'TE_probes.json').read_text())
if t not in data or args.arm not in data[t]:p.error('unknown task or unavailable arm')
v=data[t][args.arm]
if not v['cases']:p.error('abstained')
print(v['code'])
