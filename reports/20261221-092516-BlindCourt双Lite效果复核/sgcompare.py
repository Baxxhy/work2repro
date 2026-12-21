from pathlib import Path as P
import json,hashlib
def sha(s):return hashlib.sha256(s.encode()).hexdigest()
dir=next(P('native-lite-20261208-190403-aligned/output/runs').glob('*hidden-lite100'))
base=dir/'baseline_output/local_codex_gpt-6-luna'
historical={v['instance_id']:v for v in map(json.loads,(dir/'eval_tasks.jsonl').open())}
queue=json.load(open('blind-1221-014145/sgpublic.json'))
for r in map(json.loads,open('data/full_set.jsonl')):
 i=r['instance_id'];s=r['spec']['spec_id'];k=i+'_'+s
 if k not in queue:continue
 h=historical[i]
 v=next(w for w in h['surviving_specs'] if w['spec']['spec_id']==s)
 c=next(iter(json.load(open(base/(k+'.json')))['certificates'].values()))['code']
 print(k,sha(c),int(h['mask_patch']==r['mask_patch']),int(h['gold_patch']==r['gold_patch']),int(v['mutant_patch']==r['mutant_patch']))
