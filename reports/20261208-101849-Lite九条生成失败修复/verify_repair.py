import hashlib
import json
from pathlib import Path
import sys
base, repair, subset = map(Path, sys.argv[1:4])
wanted={tuple(line.split()) for line in subset.read_text().splitlines() if line.strip() and not line.startswith("#")}
def read(p):
    return json.loads(p.read_text())
def baselines(root):
    result={}
    for p in (root/"baseline_output/local_codex_gpt-6-luna").glob("*.json"):
        d=read(p)
        assert d["model"]=="gpt-6-luna" and len(d["certificates"])==1
        result[(d["instance_id"],next(iter(d["certificates"])))]=hashlib.sha256(p.read_bytes()).hexdigest()
    return result
before,after=baselines(base),baselines(repair)
assert len(wanted)==100 and len(before)==91
assert all(after.get(k)==v for k,v in before.items())
oldproof=base/"proof_results"
for p in oldproof.rglob("*.json"):
    assert p.read_bytes()==(repair/"proof_results"/p.relative_to(oldproof)).read_bytes()
proof={}
for p in (repair/"proof_results").rglob("*.json"):
    d=read(p);proof.setdefault((d["instance_id"],d["spec_id"]),[]).append(d["target_state"])
summary=read(repair/"eval_reports/summary.json")
result={"original_certificates":len(before),"preserved_original_certificates":len(before),"preserved_original_replays":len(list(oldproof.rglob("*.json"))),"total_certificates":len(after),"recovered":[[i,s,proof.get((i,s),[])] for i,s in sorted(set(after)-set(before))],"still_missing":sorted(wanted-set(after)),"counts":summary["counts"],"spec_subset":summary["spec_subset"]}
print(json.dumps(result,ensure_ascii=False,indent=2))
assert set(after)==wanted and summary["spec_subset"]["certs_scored"]==100
assert all({"gold","mutant"}.issubset(proof.get(k,[])) for k in set(after)-set(before))
