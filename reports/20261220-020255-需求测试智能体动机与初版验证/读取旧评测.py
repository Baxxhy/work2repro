from pathlib import Path
import json,csv,sys
p=Path("native-full291-retry59-1214/supplement291")
s=json.loads((p/'eval_reports/summary.json').read_text())
controls=set(s['negative_controls']['cross_spec_firing_certs'])
w=csv.writer(sys.stdout,lineterminator='\n')
w.writerow(['instance','spec','sound','fp','miss','control','hit','gold_kind','mutant_kind'])
for row in map(json.loads,open(p/'differential/all_results.jsonl')):
 assert row['model']=='gpt-6-luna'
 for sid,r in row['per_spec'].items():
  if not r['has_certificate']:continue
  k=row['instance_id']+'::local_codex_gpt-6-luna::'+sid
  hit=s['mutant_lines']['per_spec'].get(k,{}).get('mutant')
  w.writerow([row['instance_id'],sid,int(r['valid_cert'] and k not in controls),int(r['gold_firing']),int(r['missed']),int(k in controls),hit,r['gold_kind'],r['mutant_kind']])
