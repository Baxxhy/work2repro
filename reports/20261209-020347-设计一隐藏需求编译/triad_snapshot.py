"""Score the common, completed replay arms across the three runs."""
import contextlib
import io
import json
from pathlib import Path
import runpy
import sys
from collections import Counter

baseline, first, second = map(Path,sys.argv[1:])
sys.argv = [str(second/"progress.py"),str(baseline),str(second)]
with contextlib.redirect_stdout(io.StringIO()):
    audit = runpy.run_path(sys.argv[0])
proof,metrics = audit["proof"],audit["metrics"]
old,new=audit["old"],audit["new"]
keys = audit["matched"]
middle=proof(first,{f"{i}_{s}" for i,s in keys})
keys=[key for key in keys if key in middle and middle[key].keys()==new[key].keys()]
groups=[("hidden_baseline",old),("design1_round1",middle),("design1_round2",new)]
project_members={}
for key in keys:
    project_members.setdefault(key[0].split(".")[0],[]).append(key)
def score(selected):
    return {name: dict(Counter(metric for key in selected for metric, value in
                               metrics(key, group[key]).items() if value))
            for name,group in groups}
result={"paired":len(keys), "projects":{p:len(v) for p,v in project_members.items()}, "counts":score(keys),
        "by_project":{p:score(v) for p,v in project_members.items()}}
print(json.dumps(result,indent=2))
