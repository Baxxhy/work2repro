"""Summarize a completed official run, paired against the original hidden arm."""
from pathlib import Path
import json
import sys
from collections import Counter

base,experiment=map(Path,sys.argv[1:])
def read(path):
    return json.loads(path.read_text())

def results(folder):
    run=next((folder/"output/runs").iterdir())
    report=read(run/"eval_reports/per_baseline.json")["local_codex_gpt-6-luna"]
    return run,report

ref,old=results(base)
run,new=results(experiment)
tasks="eval_tasks.jsonl"
assert (ref/tasks).read_bytes()==(run/tasks).read_bytes()
specs=[s.split() for s in (base.parent/"data/lite_set.tsv").read_text().splitlines() if s.strip() and not s.startswith("#")]
pairs={f"{i}_{s}" for i,s in specs}
plans={p.parent.name for p in (experiment/"plans").glob("*/blueprint.json")}
inputs={p.parent.name for p in (experiment/"plans").glob("*/input.json")}
assert len(pairs)==100 and plans<=inputs<=pairs
generated=set()
for p in (run/"baseline_output/local_codex_gpt-6-luna").glob("*.json"):
    d=read(p)
    if d.get("certificates") and all(v.get("code","").strip() for v in d["certificates"].values()):
        generated.add(p.stem)
assert generated<=plans
measures=["gold_firings","cross_firings","detected","sound","scorable","broken","missing","certs"]
counts={k:{"baseline":old["counts"][k],"design1":new["counts"][k],"delta":new["counts"][k]-old["counts"][k]} for k in measures}
out={"lite":100,"model":"gpt-6-luna","projects":dict(Counter(i.split(".")[0] for i,s in specs)),
     "compiled":len(plans),"generation_success":len(generated),"missing_plans":sorted(pairs-plans),
     "missing_tests":sorted(pairs-generated),"counts":counts}
(experiment/"design1-comparison.json").write_text(json.dumps(out,indent=2))
