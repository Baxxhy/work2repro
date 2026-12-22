"""Only finish schema-rejected model requests. Use the same frozen contract and chosen module."""
import os, sys, json, shutil, runpy
from pathlib import Path
sys.path.append(os.environ["LANGSITE"])
import agents

def read(f):
    return json.loads(f.read_text())

def resume(s, project, text, case_contract, guide):
    orig=s.dest.parent.parent/"schema-original"/s.dest.name
    assert "Invalid schema for response_format" in (orig/"error.txt").read_text()
    assert not list(orig.glob("*-oracle/answer.json")) and not list(orig.glob("*-oracle/events.json"))
    assert not (orig/"final.py").exists()
    for f in orig.iterdir():
        if f.name in ("error.txt","prompt.txt"): continue
        if f.is_dir():shutil.copytree(f,s.dest/f.name)
        else:shutil.copy2(f,s.dest/f.name)
    calls=sorted(s.dest.glob("*/request.json"))
    s.calls=int(calls[-1].parent.name.split("-")[0])
    s.tools=len(list(s.dest.glob("exec*.py")))
    s.cost=read(s.dest/"cost.json")
    props=read(s.dest/"contract.json")
    public=dict(project=project,spec=text,case_contract=case_contract)
    assert dict(public,properties=props)==read(calls[-1])["data"]
    step=read(s.dest/"chosen.json")["step"]
    module,={read(f.parent/"answer.json")["module"] for f in calls if read(f)["role"]=="scenario"
             and read(f)["data"]["turns_left"]==9-step and (f.parent/"answer.json").exists()}
    assert module
    return agents.oracle(s,public,dict(props=props,module=module))["code"]

agents.generate=resume
runpy.run_path(os.environ["HERE"]+"/official.py",run_name="__main__")
