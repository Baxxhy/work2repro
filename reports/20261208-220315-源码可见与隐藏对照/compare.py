from pathlib import Path
import json
def load(pattern):
    run=next(Path(".").glob(pattern))
    data={}
    for line in (run/"differential/all_results.jsonl").read_text().splitlines():
        t=json.loads(line)
        for s,v in t["per_spec"].items():
            if v["has_certificate"]:
                data[t["instance_id"],s]=v
    return data
visible=load("SC-align/eval_output_luna_lite/runs/lite-repair-*")
hidden=load("native-lite-*-aligned/output/runs/*")
assert visible.keys()==hidden.keys() and len(visible)==100
for key in ("valid_cert","cert_broken"):
    counts=[sum(bool(v[key])==a and bool(hidden[i][key])==b for i,v in visible.items()) for a,b in [(True,True),(True,False),(False,True),(False,False)]]
    print(key,counts)
print("common_scorable_valid",[(sum(bool(data[i]["valid_cert"]) for i in visible if not visible[i]["cert_broken"])) for data in (visible,hidden)])
