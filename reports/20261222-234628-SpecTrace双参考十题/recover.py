"""Re-enter only a setup failure with no model session, using native --skip-existing."""
import os,json,sys,subprocess,shutil,hashlib,time
from pathlib import Path
group=Path(sys.argv[1])
ref=group.name.split("-")[1]
while len(list(group.glob("runs/*/baseline_output/*/*.json")))<10:time.sleep(10)
def digest(f):return hashlib.sha256(f.read_bytes()).hexdigest()
for i in range(3):
    cached={}
    need=[]
    for f in group.glob("runs/*/baseline_output/*/*.json"):
        a=json.loads(f.read_text())
        if a["raw_output"].startswith("ERROR:") and not a.get("attempts"):
            assert "Task state setup failed:" in a["raw_output"] and not (group/"raw"/f.stem).exists()
            assert not a["certificates"] and a["cost"].get("input_tokens",0)==0
            need.append(f)
        else:cached[f]=digest(f)
    if not need:break
    dest=group/("preflight-failure-%d"%time.time_ns())
    dest.mkdir()
    for f in need:shutil.copyfile(f,dest/f.name)
    env=dict(os.environ,JOBS="1")
    if group.parent.name=="release":env.update(PRIOR=str(Path.cwd()))
    with (dest/"resume.log").open("w") as out:
        subprocess.run(["bash","SpecTrace/launch.sh","trace",ref,"2"],cwd=group.parent,env=env,stdout=out,stderr=subprocess.STDOUT,check=True)
    assert all(digest(f)==v for f,v in cached.items())
    print("Preserved",len(cached),"cached. Requested",len(need),"setup retries.",flush=True)
else:raise RuntimeError("Check setup results")
