import json
from pathlib import Path
from airflow_study import predicates
p=Path(__file__).parent
targets={"ONE_SUCCESS":["ALL_SUCCESS","NONE_FAILED_MIN_ONE_SUCCESS","NONE_FAILED"],"NONE_FAILED_MIN_ONE_SUCCESS":["NONE_FAILED","IGNORE_INDIRECT_FAILURE","IGNORE_DIRECT_FAILURE","ONE_SUCCESS","ALL_SUCCESS"]}
out=[]
for f in sorted(p.glob("free-*.json")):
    rule=f.stem.split("-")[1]
    cases=json.loads(f.read_text())
    valid=[x for x in cases if x["eligible"]==predicates(x["states"])[rule]]
    missed=[m for m in targets[rule] if all(predicates(x["states"])[m]==x["eligible"] for x in valid)]
    out.append(dict(file=f.name,cases=len(cases),correct=len(valid),missed=missed))
(p/"自由预算核验.json").write_text(json.dumps(out,indent=2))
assert len(out)==4 and all(x["cases"]==x["correct"] and not x["missed"] for x in out)
