"""Private diagnostic, run after freezing. Never pass these observations to a generation session."""
import ast
import json
from pathlib import Path
import sys

def read(f):
    return json.loads(f.read_text()) if f.exists() else {}

for group in ("trace-gold","trace-mutant"):
    assert len(list(Path(group).glob("runs/*/baseline_output/*/*.json")))==10
    for raw in sorted(Path(group).glob("raw/*")):
        repo=raw.name.split(".")[0]
        if len(sys.argv)>1 and not any(k in repo for k in sys.argv[1:]):continue
        print(group,repo)
        props=read(raw/"contract.json")
        draft=read(raw/"draft.json")
        chosen=read(raw/"chosen.json")
        step=chosen.get("step")
        print(chosen)
        for p in props:
            k=p["id"]
            a=draft.get(k,{})
            print(k, p["channel"],p["field"],p["op"],p["expect"][:140],p["pre"][:140],a.get("test","")[:90],
                  a.get("reason","")[:220] if not a.get("supported") else "")
        code=raw/"final.py"
        if not code.exists():
            print((raw/"error.txt").read_text().splitlines()[-2][:200])
            continue
        node=ast.parse(code.read_text())
        for n in node.body:
            if isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id in ("target","_milestones") for t in n.targets):print(ast.unparse(n))
            if isinstance(n,ast.ImportFrom) and any((a.asname or a.name)=="target" for a in n.names):print(ast.unparse(n))
        print("repair",str(read(raw/"decision.json"))[:350])
        for r in read(raw/"audit.json"):
            statuses=[(k,z.get("truth"),z.get("activated"),z.get("before")) for k,z in r.get("props",{}).items() if z.get("pre")]
            if r["i"]<1 or r.get("trace",{}).get("events") or any(not a[1] for a in statuses):
                print(r["i"],r.get("inputs","")[:135],r.get("observations","")[:175],str(r.get("trace",{}).get("events"))[:95],statuses)
        for r in Path(group).glob("runs/*/proof_results/**/*.json"):
            if repo not in str(r):continue
            d=read(r)
            if d.get("target_state") in ("gold","mutant") and d.get("kind")!="passed":
                print(d["target_state"],d.get("kind"),(d.get("proof_output") or "")[-520:])
