"""Read-only prompt checks, run in native-lite-20261208-190403-aligned with project venv."""
from pathlib import Path
from collections import Counter
import json, hashlib, jinja2
run, = Path("output/runs").iterdir()
meta=json.loads((run/'run_metadata.json').read_text())
t=jinja2.Environment(loader=jinja2.FileSystemLoader('../SC-align/eval_pipeline/prompts')).get_template('baseline_factory_oracle_task.j2')
specs={x["instance_id"]+'_'+s["spec"]["spec_id"]:s for x in map(json.loads,open(run/'eval_tasks.jsonl')) for s in x['surviving_specs']}
counts=Counter()
for p in Path('audit').glob('*.json'):
    d=json.loads(p.read_text())
    s=specs[p.stem]
    text=t.render(spec={**s['spec'],'case_contract':s['case_contract']},previous_violations=[],
                  max_agent_steps=meta['max_agent_steps'],reference_is_mutant=False)
    counts[hashlib.sha256(text.encode()).hexdigest()==d['prompt_sha256'],
           all(f['original_code_verified'] for f in d['files'])]+=1
assert counts=={(True,True):100},counts
print(counts)
