"""Report generation health without reading evaluation inputs or scores."""
import datetime, json, time
from pathlib import Path
from collections import Counter

def read(f):
    return json.loads(f.read_text())

print(datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=8))).isoformat())
for g in map(Path,["trace-gold","trace-mutant"]):
    raw=list(g.glob("raw/*"))
    answers=list(g.glob("raw/*/*/answer.json"))
    models=Counter()
    for f in answers:
        d=json.loads((f.parent/"rpc.log").read_text().splitlines()[0])
        models[d["model"],d["reasoningEffort"]]+=1
    print(g,"started",len(raw),"answers",dict(models),"attempt errors",len(list(g.glob("raw/*/*/error.txt"))),
          "task failures",len(list(g.glob("raw/*/error.txt"))),"finals",len(list(g.glob("raw/*/final.py"))),
          "submissions",len(list(g.glob("runs/*/baseline_output/*/*.json"))))
    for p in sorted(raw):
        current=sorted(p.glob("*/request.json"))
        stage="starting"
        if current:
            stage=current[-1].parent.name+" "+str(round(time.time()-current[-1].stat().st_mtime))+"s"
        if (p/"error.txt").exists():
            stage="failed"
        if (p/"final.py").exists():
            rows=read(p/"final-audit.json")
            stage="final "+str(dict(Counter(r["status"] for r in rows)))
        print(" ",p.name.split(".")[0],stage)
