"""Run from the completed run directory. Export only decision metadata and scores."""
from pathlib import Path
import json
def read(p):
    return json.loads(p.read_text())
run,=Path("output/runs").iterdir()
counts=read(run/"eval_reports/summary.json")["counts"]
rows={}
for p in sorted(Path("decisions").glob("*/decision.json")):
    key=p.parent.name
    decision=read(p)
    path=p.with_name("binding.json")
    binding=read(path) if path.exists() else {}
    cert=read(run/"baseline_output/local_codex_gpt-6-luna"/(key+".json"))
    code="\n".join(c.get("code","") for c in (cert.get("certificates") or {}).values())
    row=dict(status=decision["status"],sensitive=bool(decision.get("sensitive")),
             shared=bool(decision.get("plan",{}).get("shared")),search=decision.get("search",[]),
             generated=bool(code.strip()),attached="_param_original = check_case" in code,
             relation=bool(binding.get("relation")))
    if row["search"]:
        row.update(compatible_options=decision.get("compatible_options"),review=decision.get("review"))
    rows[key]=row
assert len(rows)==100==counts["certs"]
print(json.dumps(dict(counts=counts,rows=rows),indent=2))
