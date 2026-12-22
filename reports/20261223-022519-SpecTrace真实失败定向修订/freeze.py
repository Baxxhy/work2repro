"""Run from the experiment root after stage 2. No evaluation outcomes required."""
from pathlib import Path
import datetime, hashlib, json, sys

base=Path(sys.argv[1])
read=lambda p:json.loads(p.read_text())
digest=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
ids=dict(line.split() for line in Path("SpecTrace/lite10.tsv").read_text().splitlines() if line.strip())
assert len(ids)==10
for name in ("trace-gold","trace-mutant"):
    g=Path(name)
    files=sorted(g.glob("runs/*/baseline_output/*/*.json"))
    assert len(files)==10 and {read(f)["instance_id"] for f in files}==set(ids)
    inputs=[]
    for f in files:
        d=read(f)
        iid=d["instance_id"]
        sid=ids[iid]
        p=g/"raw"/(iid+"_"+sid)
        prior=base/p
        assert d["model"]=="gpt-6-luna"
        code=(p/"final.py").read_text()
        assert d["certificates"][sid]["code"]==json.loads(d["raw_output"])["certificates"][sid]["code"]==code
        for k,h in read(p/"origin.json").items():
            assert digest(prior/k)==h
        for call in p.glob("*/request.json"):
            q=read(call)
            role=q["role"]
            assert role in ("oracle-search","oracle-real","oracle-semantic","scenario-diagnose","scenario-integration","scenario-finish")
            if role.startswith("oracle"):
                assert set(q["data"])<=set("spec project contract judge original current instruction search feedback retry".split())
                for r in q["data"].get("original",[])+q["data"].get("current",[]):
                    assert set(r)=={"i","status","x","witness","judge_lines"}
            if (call.parent/"answer.json").exists():
                assert json.loads((call.parent/"rpc.log").read_text().splitlines()[0])==dict(model="gpt-6-luna",reasoningEffort="medium")
        inputs.append(p/"final.py")
    manifest=Path(name+".submissions")
    lines="".join(f"{digest(f)}  {f}\n" for f in files+inputs)
    if manifest.exists():
        assert manifest.read_text()==lines
    else:
        manifest.write_text(lines)
    print(name,len(files),digest(manifest))
print(datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=8))).isoformat())
