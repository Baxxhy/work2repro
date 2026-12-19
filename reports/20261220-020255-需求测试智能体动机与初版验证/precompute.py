from pathlib import Path
import json,sys,os,hashlib,concurrent.futures
base=Path(__file__).resolve().parent
keys=set(tuple(a.split()) for a in (base.parent/(base.name+'-formal')/'four.tsv').read_text().splitlines())
specs={}
for line in open(base.parent/'data/full_set.jsonl'):
 r=json.loads(line)
 k=r['instance_id'],r['spec']['spec_id']
 if k in keys: specs['_'.join(k)]={'text':r['spec']['text']}
assert len(specs)==4
def work(arm):
 import subprocess
 d=base.parent/(base.name+'-'+arm)
 for stem,spec in sorted(specs.items()):
  print(arm,stem,spec,flush=True)
  a=d/'decisions'/stem/'audit.json'
  if a.exists():continue
  program='from plan import augment;augment("/root/.local/bin/codex","gpt-6-luna","",'+repr(spec)+','+repr(stem)+','+repr(arm)+')'
  subprocess.run([sys.executable,'-c',program],cwd=d,check=True)
  print(arm,stem,[x.get('issues',x.get('error')) for x in json.loads(a.read_text())],flush=True)
with concurrent.futures.ThreadPoolExecutor(2) as pool:list(pool.map(work,('formal','review')))
