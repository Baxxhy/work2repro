"""Private post-scoring review. Run only after all submissions are frozen."""
import json, os, ast
from pathlib import Path
pairs=[line.split() for line in Path("lite10.tsv").read_text().splitlines()]
groups=list(map(Path,["ordinary-gold","release/trace-gold","ordinary-mutant","release/trace-mutant"]))
for g in groups:assert len(list(g.glob("runs/*/baseline_output/*/*.json")))==10
def read(p):return json.loads(p.read_text())
by={}
for line in (Path(os.environ["G"])/"data/full_set.jsonl").read_text().splitlines():
    x=json.loads(line)
    if [x["instance_id"],x["spec"]["spec_id"]] in pairs:
        by[x["instance_id"]]=x["mutant_patch"]
for iid,sid in pairs:
    print(iid,sid)
    print("\n".join(line for line in by[iid].splitlines() if line.startswith(("+","-")) and not line.startswith(("+++","---")))[:900])
    for g in groups:
        folder=g/"raw"/(iid+"_"+sid)
        f=folder/"final.py"
        if not f.exists():
            print(g,"no submission")
            continue
        code=f.read_text()
        node=ast.parse(code)
        targets=[ast.unparse(n.value) for n in node.body if isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id=="target" for t in n.targets)]
        checks=[ast.unparse(n.test) for n in ast.walk(node) if isinstance(n,ast.Assert)]
        print(g,targets,"; ".join(checks)[:500])
        for r in g.glob("runs/*/proof_results/**/*.json"):
            if iid not in str(r):continue
            d=read(r)
            if d.get("target_state")=="gold" and d.get("kind")!="passed":print(d.get("proof_output","")[-450:])
