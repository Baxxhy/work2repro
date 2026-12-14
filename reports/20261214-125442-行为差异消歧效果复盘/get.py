import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
A=Path('native-lite-20261208-190403-aligned/output/runs/2026-12-08__11-09-15__hidden-lite100')
B=Path('behavior-lite100-1214-011321-run/output/runs/2026-12-13__17-18-21__behavior-diff-lite100')
model='local_codex_gpt-6-luna'
def getfile(p):return json.loads(p.read_text())
def get(f):
 k=f.stem
 x=getfile(f)
 run=B if f.is_relative_to(B) else A
 r={'key':k,'job':'b' if run==B else 'a','test':next(iter(x['certificates'].values()))['code'],'proof':{}}
 for state in ('gold','mutant'):
  y=getfile(run/'proof_results'/model/(k+'_'+state+'.json'))
  try:
   q=json.loads(y['proof_output'].split('__FACTORY_ORACLE_DRIVER_RESULT__')[-1])
   r['proof'][state]=[q.get(a) for a in ('kind','cases_seen','first_failure_index','error')]
  except Exception:r['proof'][state]=[y['kind'],None,None,y.get('error')]
 return r
files=[p for base in [B,A] for p in (base/'baseline_output'/model).glob('*.json')]
with ThreadPoolExecutor(8) as pool:
 for x in pool.map(get,files):print(json.dumps(x),flush=True)
