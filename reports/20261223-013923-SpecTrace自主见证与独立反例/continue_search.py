"""Resume the same generation before grading. No proof results or differential information read."""
import json, os, runpy, shutil, sys
from pathlib import Path
sys.path.append(os.environ["LANGSITE"])
import agents

def read(p):
    return json.loads(p.read_text())

def resume(s,project,text,case_contract,guide):
    root=s.dest.parents[2]
    orig=root.parent/"release"/s.dest.parent.parent.name/"raw"/s.dest.name
    assert orig.is_dir() and not list(orig.parents[1].glob("runs/*/proof_results/**/*.json"))
    for f in orig.iterdir():
        if f.name in ("prompt.txt","final.py","error.txt"):continue
        if f.is_dir():shutil.copytree(f,s.dest/f.name)
        else:shutil.copy2(f,s.dest/f.name)
    if (orig/"error.txt").exists():
        raise RuntimeError("Preserved original generation failure: "+(orig/"error.txt").read_text()[-240:])
    req=sorted(orig.glob("*/request.json"))
    s.calls=int(req[-1].parent.name.split("-")[0])
    s.tools=len(list(orig.glob("exec*.py")))
    s.cost=read(orig/"cost.json")
    public=dict(project=project,spec=text)
    assert read(req[0])["data"]==public
    draft=read(orig/"draft.json")
    decision=read(orig/"decision.json")
    if decision.get("feedback",{}).get("outcomes"):
        return (orig/"final.py").read_text()
    first=read(orig/"scenario-chosen.json")["scene"]
    last=read(orig/"debug-chosen.json")["scene"]
    assert agents.certificate(last,draft["judge"])==(orig/"final.py").read_text()
    state=dict(read(orig/"plan.json"),contract=draft["contract"],judge=draft["judge"],scene=first)
    result=agents.oracle(s,public,state,attempts=[2])
    if result["judge"]==draft["judge"]:
        # The combined test inspected by Scenario is unchanged. Re-apply the new contrasts to that test.
        if result["search"]:
            audit=agents.run(s,last,draft["judge"],result["search"])
            agents.save(s.dest/"final-audit.json",audit)
        else:
            shutil.copy2(orig/"decision.json",s.dest/"decision.json")
        return (orig/"final.py").read_text()
    # The old debug attempts remain in the original unscored run and their usage stays in the ledger.
    saved=s.dest/"prior-debug"
    saved.mkdir()
    for f in s.dest.glob("debug*.json"):
        shutil.move(str(f),saved/f.name)
    return agents.scenario(s,dict(public,case_contract=case_contract),guide,dict(state,**result))["code"]

agents.generate=resume
runpy.run_path(os.environ["HERE"]+"/official.py",run_name="__main__")
