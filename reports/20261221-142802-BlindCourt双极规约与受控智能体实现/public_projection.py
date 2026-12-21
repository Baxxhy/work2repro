"""Run from the analysis folder. Return only exposed text and entry-point names."""
import subprocess, json
from pathlib import Path
D=Path(__file__).resolve().parent
code=r'''
import json,sys
db={};entries={}
for row in map(json.loads,open('data/full_set.jsonl')):
    r=row["spec"]
    key=row['instance_id']+'_'+r['spec_id']
    db[key]=dict(text=r['text'],repo=key.split('.')[0])
    entries[key]=[o['file'].removeprefix('/root/my_repo/')+':'+o['function'] for o in r['code_mapping'] if o['function']!='module-level import']
print(json.dumps([db,entries]))
'''
cmd=['ssh','-o','BatchMode=yes','-o','ClearAllForwardings=yes','4x3090','cd /root/Baxxhy/work2/benchmarks/SpecGuardBench && python3 -B -']
db,entries=json.loads(subprocess.check_output(cmd,input=code,text=True))
assert len(db)==len(entries)==291
for target,data in [('.sg.json',db),('.entry.json',entries)]:
    p=D/target
    if p.exists():
        old=json.loads(p.read_text())
        diff=[k for k in data if data[k]!=old.get(k)]
        print(target,'already present',len(old),'different',len(diff),diff[:1])
    else:p.write_text(json.dumps(data))
