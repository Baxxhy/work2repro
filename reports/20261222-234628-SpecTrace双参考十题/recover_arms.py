"""Retry only an official Git initialization failure before any certificate was run."""
import os,sys,time,json,hashlib,subprocess,shutil
from pathlib import Path
def sha(f):
    return hashlib.sha256(f.read_bytes()).digest()
for name in sys.argv[1:]:
    g=Path(name)
    method,ref=g.name.split("-")
    while not list(g.glob("runs/*/eval_reports/summary.json")):time.sleep(10)
    run,=list(g.glob("runs/*"))
    for iteration in range(4):
        keep={f:sha(f) for f in run.glob("baseline_output/*/*.json")}
        retry=[]
        for f in run.glob("proof_results/**/*.json"):
            r=json.loads(f.read_text())
            if "git re-init failed" in str(r.get("error")):
                assert "Failed to prepare" in r["error"]
                retry.append(f)
            else:keep[f]=sha(f)
        if not retry:break
        print(g,"Retrying only", [f.name for f in retry],flush=True)
        folder=g/("arm-recovery-%d"%time.time_ns())
        folder.mkdir()
        for sub in ("eval_reports","differential"):shutil.copytree(run/sub,folder/sub)
        for f in retry:shutil.move(str(f),str(folder/f.name))
        with (folder/"resume.log").open("w") as log:
            subprocess.run(["bash","SpecTrace/launch.sh",method,ref,"3","4","5"],cwd=g.parent,
                env=dict(os.environ,JOBS="1"),stdout=log,stderr=subprocess.STDOUT,check=True)
        assert all(sha(f)==v for f,v in keep.items())
        assert all(f.exists() for f in retry)
        print("Preserved",len(keep),"submissions and successful or semantic outcomes.",flush=True)
    else:raise RuntimeError("Inspect last replay")
    print(g,"verified",flush=True)
