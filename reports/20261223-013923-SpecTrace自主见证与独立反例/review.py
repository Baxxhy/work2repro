"""Check labels and revisions on a frozen run. Inspect before claiming semantic improvements."""
import json
from pathlib import Path
def read(f):return json.loads(f.read_text()) if f.exists() else {}
for g in map(Path,["trace-gold","trace-mutant"]):
    assert len(list(g.glob("runs/*/baseline_output/*/*.json")))==10
    for f in sorted(g.glob("raw/*/decision.json")):
        d=read(f)
        if "attempt" not in d:continue
        search=read(f.parent/("search%d.json"%d["attempt"]))
        rules={p["id"]:p for p in search["search"]["contrasts"]}
        seen=set()
        for row in search["rows"]:
            for p in row.get("audit",{}).get("pairs",[]):
                k=p["id"]
                if k in seen:continue
                seen.add(k)
                rule=rules[k]
                print(g.name,f.parent.name.split(".")[0],k,rule["kind"],p["results"],str(p["path"])[:80],p["good"][:100],p["other"][:100])
                print(rule["argument"][:260])
        if (f.parent/"revision.json").exists():
            print("revision",d["selected"])
            revisions=sorted(f.parent.glob("*-oracle-revise/answer.json"))
            if revisions:print(read(revisions[-1])["reason"][:370])
