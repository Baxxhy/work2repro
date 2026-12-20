import gzip,json,sys
from pathlib import Path as P
from concurrent.futures import ThreadPoolExecutor
def rd(f):return json.loads(P(f).read_text())
m="local_codex_gpt-6-luna"
s=rd("eval_reports/summary.json")
t={a["instance_id"]+"_"+b["spec"]["spec_id"]:b for a in map(json.loads,open("eval_tasks.jsonl")) for b in a["surviving_specs"]}
def run(it):
 i,j,o=it
 k=i+"_"+j;uid=i+"::"+m+"::"+j
 out=dict(k=k,o=o,cross=uid in s['negative_controls']['cross_spec_firing_certs'],cov=s['mutant_lines']['per_spec'].get(uid,{}))
 a=rd(P('baseline_output')/m/(k+'.json'))
 out["code"]=next(iter(a['certificates'].values()))['code']
 out["t"]=t[k]
 for arm in ['gold','mutant']:
  b=rd(P("proof_results")/m/(k+"_"+arm+".json"))
  out[arm]=str(b.get('proof_output',''))[-1600:]
 return out
items=[(d['instance_id'],j,o) for d in map(json.loads,open('differential/all_results.jsonl')) for j,o in d['per_spec'].items()]
assert len(items)==291
with ThreadPoolExecutor(8) as p:
 sys.stdout.buffer.write(gzip.compress(json.dumps(list(p.map(run,items))).encode(),2))
