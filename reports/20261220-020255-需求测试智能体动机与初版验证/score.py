from pathlib import Path
import csv,sys,json,hashlib,ast
w=csv.writer(sys.stdout,lineterminator='\n')
w.writerow(['arm','id','status','control','hit','gold','mutant','target','asserts','sha256','secs','control_count'])
for arm in ['direct','review','formal']:
 base=Path('../reqformal-1220-020255-'+arm)
 paths=list(base.glob('output/runs/*/eval_reports/summary.json'))
 if not paths:continue
 p=paths[0].parents[1];s=json.loads(paths[0].read_text())
 assert len(paths)==1 and s['spec_subset']['certs_scored']==4
 controls=set(s['negative_controls']['cross_spec_firing_certs'])
 count=0
 for row in map(json.loads,open(p/'differential/all_results.jsonl')):
  assert row['model']=='gpt-6-luna'
  for sid,r in row['per_spec'].items():
   if not r['has_certificate']:continue
   k=row['instance_id']+'::local_codex_gpt-6-luna::'+sid
   hit=s['mutant_lines']['per_spec'].get(k,{}).get('mutant')
   status='broken' if r['cert_broken'] else 'fp' if r['gold_firing'] else 'miss' if r['missed'] else 'control' if k in controls else 'sound' if r['valid_cert'] else 'unknown'
   count+=int(status=='sound')
   o=json.loads((p/'baseline_output/local_codex_gpt-6-luna'/(row['instance_id']+'_'+sid+'.json')).read_text())
   code=o['certificates'][sid]['code']
   tree=ast.parse(code)
   target=next((ast.unparse(n.value) for n in tree.body if isinstance(n,ast.Assign) and ast.unparse(n.targets[0])=='target'),'')
   w.writerow([arm,sid,status,int(k in controls),hit,r['gold_kind'],r['mutant_kind'],target,sum(isinstance(n,ast.Assert) for n in ast.walk(tree)),hashlib.sha256(code.encode()).hexdigest(),round(o['wall_time_seconds'],2),s['negative_controls']['per_cert'][k]['runs']])
 assert count==s['counts']['sound']
