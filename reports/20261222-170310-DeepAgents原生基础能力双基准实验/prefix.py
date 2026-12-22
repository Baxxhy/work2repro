from pathlib import Path
import json,shutil,subprocess
old=Path('.runs/recovered')
out=Path('.runs/complete')
out.mkdir(exist_ok=True)
lost={}
for k in Path('sample.txt').read_text().split():
 for f in (old/k).glob('calls/*/events.jsonl'):
  msgs=[e['item']['text'] for e in map(json.loads,f.open()) if 'item' in e]
  parsed=[]
  for m in msgs:
   try: parsed.append(json.loads(m))
   except ValueError:pass
  if any(a.get('tool_calls') for a in parsed) and k in json.load(open('lost.json')):continue
  for msg in msgs[:-1]:
   try:r=json.JSONDecoder().raw_decode(msg.strip())[0]
   except ValueError:continue
   if isinstance(r,dict) and r.get('tool_calls'):
    lost.setdefault(k,[]).append(f.parent.name);break
 if k not in lost and not (out/k).exists():(out/k).symlink_to((old/k).resolve())
dst=Path('rpcprefix')
dst.mkdir(exist_ok=True)
for f in [*Path('rpcfix').glob('*.py'),Path('rpcfix/schema.json')]:shutil.copy(f,dst)
p=dst/'model.py'
p.write_text(p.read_text().replace("parsed=json.loads(item['text'])","parsed=json.JSONDecoder().raw_decode(item['text'].strip())[0]"))
Path('prefix.json').write_text(json.dumps(lost,indent=2))
print(len(lost),lost,flush=True)
with open('prefix.sha256','w') as w:subprocess.run(['sha256sum','prefix.py','prefix.json',*sorted(dst.glob('*.py')),dst/'schema.json'],stdout=w,check=True)
if lost:subprocess.run(['python','-u','rpcprefix/main.py','complete',*lost],check=True)
subprocess.run(['python','-u','rpcprefix/grade.py','complete'],check=True)
