"""Restore first structured tool request before the sender issued speculative continuations."""
from pathlib import Path
import json,shutil,hashlib,subprocess
orig=Path('deepagents_base')
dst=Path('rpcfix')
dst.mkdir(exist_ok=True)
for f in [*orig.glob('*.py'),orig/'schema.json']:shutil.copy(f,dst)
p=dst/'model.py'
t=p.read_text().replace("response=json.loads([i for i in items if i['type']=='agent_message'][-1]['text'])","""messages_out=[]
        for item in items:
            try: parsed=json.loads(item['text'])
            except ValueError: continue
            if isinstance(parsed,dict) and isinstance(parsed.get('tool_calls'),list) and 'text' in parsed:
                messages_out.append(parsed)
        response=next((it for it in messages_out if it['tool_calls']),messages_out[-1])""")
t=t.replace('events=turn(p,instruction,payload,schema)',"""first=Path('.runs/formal',self.folder.name,'calls','1')
                if p.name=='1' and (first/'events.jsonl').exists() and all(read(first/'request.json')[key]==read(p/'request.json')[key] for key in ('model','reasoning_effort','tools','messages')):
                    events=list(map(json.loads,(first/'events.jsonl').open()))
                    (p/'rpc.log').write_bytes((first/'rpc.log').read_bytes())
                    (p/'reuse').write_text(str(first))
                else: events=turn(p,instruction,payload,schema)""")
p.write_text(t)
base=Path('.runs/formal')
out=Path('.runs/recovered')
out.mkdir(exist_ok=True)
lost={}
for k in Path('sample.txt').read_text().split():
 assert (base/k/'done.json').is_file()
 for f in (base/k).glob('calls/*/events.jsonl'):
  msgs=[e['item']['text'] for e in map(json.loads,f.open()) if 'item' in e]
  for msg in msgs[:-1]:
   try:r=json.loads(msg)
   except ValueError:continue
   if isinstance(r,dict) and r.get('tool_calls'):
    lost.setdefault(k,[]).append(f.parent.name);break
 if k not in lost and not (out/k).exists():(out/k).symlink_to((base/k).resolve())
Path('lost.json').write_text(json.dumps(lost,indent=2))
print(len(lost),lost,flush=True)
with open('recovery.sha256','w') as w:subprocess.run(['sha256sum','recover.py','lost.json',*sorted(dst.glob('*.py')),dst/'schema.json'],stdout=w,check=True)
if lost:subprocess.run(['python','-u','rpcfix/main.py','recovered',*lost],check=True)
subprocess.run(['python','-u','rpcfix/grade.py','recovered'],check=True)
