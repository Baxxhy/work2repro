"""Read-only progress report. Times are local to the experiment host."""
import time, json
from pathlib import Path
for root in map(Path,["ordinary-gold","ordinary-mutant","trace-gold","trace-mutant","release/trace-gold","release/trace-mutant"]):
    if not root.is_dir():continue
    def count(p):return len(list(root.glob(p)))
    running=[]
    for p in root.glob("raw/*"):
        if (p/"error.txt").exists() or (p/"final.py").exists():continue
        req=sorted(p.glob("*/request.json"))
        if req:running.append((p.name.split(".")[0],req[-1].parent.name,int(time.time()-req[-1].stat().st_mtime)))
    print(root,"submits",count("runs/*/baseline_output/*/*.json"),"final",count("raw/*/final.py"),"failed",count("raw/*/error.txt"),"arms",count("runs/*/proof_results/**/*.json"),"report",count("runs/*/eval_reports/summary.json"),running)
    if root.parent.name=="release":
        for e in root.glob("raw/*/error.txt"):print(e.name,e.read_text()[-240:])
    for f in [Path(str(root)+".score.log")]:
        if f.exists() and ('Traceback' in f.read_text() or 'ERROR' in f.read_text()):print(f,"review log")
