import json
from pathlib import Path as P
base=next(P('../native-lite-20261208-190403-aligned/output/runs').glob('*hidden-lite100'))/'baseline_output/local_codex_gpt-6-luna'
items={}
for k in json.load(open('sgpublic.json')):
 f=base/(k+'.json')
 if not f.is_file():print('missing',k);continue
 a=json.load(f.open())
 if a.get('certificates'):
  c=next(iter(a['certificates'].values()))['code']
  if c:items[k]=c
print(len(items))
for k in items:
 if k.endswith(('lv1_S41','lv1_S17','lv1_S18')):print(k,items[k][:360])
P('sgdraft.json').write_text(json.dumps(items))
