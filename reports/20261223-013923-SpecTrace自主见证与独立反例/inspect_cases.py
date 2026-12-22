"""Review only frozen submissions, outside all generation contexts."""
import ast, json, sys
from pathlib import Path
def read(p):
    return json.loads(p.read_text()) if p.exists() else {}
for root in map(Path,["trace-gold","trace-mutant"]):
    assert len(list(root.glob("runs/*/baseline_output/*/*.json")))==10
    for raw in sorted(root.glob("raw/*")):
        repo=raw.name.split(".")[0]
        if len(sys.argv)>1 and not any(w in repo for w in sys.argv[1:]):continue
        print(root.name,repo)
        f=raw/"final.py"
        if not f.exists():
            print((raw/"error.txt").read_text().splitlines()[-2][:200])
            continue
        d=read(raw/"decision.json")
        node=ast.parse(f.read_text())
        for n in node.body:
            if isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id=="target" for t in n.targets):
                print(ast.unparse(n)[:170])
            if isinstance(n,ast.ImportFrom) and any((a.asname or a.name)=="target" for a in n.names):print(ast.unparse(n))
            if isinstance(n,ast.FunctionDef) and n.name=="_judge":
                print(" | ".join(ast.unparse(x.test) for x in ast.walk(n) if isinstance(x,ast.Assert))[:530])
        print("accepted",d.get("selected"),"signals",str(d.get("feedback",{}))[:330])
        for phase in ("scenario","debug"):
            cfg=read(raw/(phase+"-chosen.json"))
            f=raw/(phase+str(cfg.get("step"))+".json")
            report=read(f)
            print(phase,cfg.get("step"),str(report.get("missing"))[:170])
        final=read(raw/"final-audit.json")
        shown=set()
        for row in final:
            if row["status"] in shown:continue
            shown.add(row["status"])
            print(row["i"],row["status"],row.get("x","")[:145],row.get("y","")[:185],row.get("detail","")[-95:])
        for p in root.glob("runs/*/proof_results/**/*.json"):
            if repo not in str(p):continue
            r=read(p)
            if r.get("target_state") in ("gold","mutant"):print(r["target_state"],r.get("kind"))
