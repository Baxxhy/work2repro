"""Export hash and status evidence, excluding production code, observations and agent prompts."""
from pathlib import Path
import json, hashlib, csv, collections, sys

base=Path(sys.argv[1])
out=Path("export")
out.mkdir(exist_ok=True)
read=lambda p:json.loads(p.read_text())
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
write=lambda f,data: (out/f).write_text(json.dumps(data,ensure_ascii=False,indent=2)+"\n")

def table(name, rows):
    with (out/name).open("w") as fp:
        w=csv.DictWriter(fp, list(rows[0]),lineterminator="\n")
        w.writeheader()
        w.writerows(rows)

events,rows,source,paired=[],[],{},[]
for p in sorted(Path(".").glob("trace-*/raw/*")):
    if not p.is_dir():continue
    ident=dict(group=p.parts[0],task=p.name)
    prev=base/p
    origin=read(p/"origin.json")
    source[str(p)]=origin
    for k,h in origin.items():
        assert sha(prev/k)==h
    checkpoint=read(p/"checkpoint.json")["calls"]
    for req in sorted(p.glob("*/request.json")):
        d=req.parent
        model=json.loads((d/"rpc.log").read_text().splitlines()[0])
        cost=read(d/"events.json")[-1]["usage"] if (d/"events.json").exists() else {}
        events.append(dict(**ident,turn=d.name,initial=int(int(d.name.split("-")[0])<=checkpoint),**model,request=sha(req),answer=sha(d/"answer.json") if (d/"answer.json").exists() else "",
            **{k:cost.get(k,0) for k in ("input_tokens","output_tokens","cached_input_tokens","reasoning_output_tokens")}))
    old=read(prev/"final-audit.json")
    initial=read(p/"initial.json")
    mid=read(p/"scenario-diagnose.json")["rows"] if (p/"scenario-diagnose.json").exists() else initial
    for f in sorted(p.glob("finish?.json")):
        trial=read(f)["rows"]
        if trial and all(r["status"]!="error" and "witness_error" not in r for r in trial):mid=trial
    final=read(p/"final-audit.json")
    real=mid
    for f in sorted(p.glob("real-candidate?.json")):
        trial=read(f)["rows"]
        if trial and all(r["status"]!="error" for r in trial):real=trial
    for req in sorted(p.glob("*-oracle-semantic/request.json")):
        assert read(req)["data"]["judge"]==read(sorted(p.glob("real-candidate?.json"))[-1])["judge"]
    state=lambda rr:"".join(dict(pass_="P",reject_="R",error_="E")[r["status"]+"_"] for r in rr)
    d=read(p/"decision.json")
    rows.append(dict(**ident,v3=state(old),start=state(initial),scenario=state(mid),final=state(final),
        scene=int(d["scene_changed"]),judge=int(d["judge_changed"]),attack=int((p/"attack.json").exists()),
        unchanged=int(sha(p/"final.py")==origin["final.py"]),v3_sha=origin["final.py"],final_sha=sha(p/"final.py"),
        missing=" ".join(d["missing"]),real=state(real),
        initial_record=sha(p/"initial.json"),final_record=sha(p/"final-audit.json")))
    for f in sorted(list(p.glob("*-replay-*.json"))+list(p.glob("attack.json"))):
        rr=read(f)
        for r in rr["rows"] if isinstance(rr,dict) else rr:
            for pair in r.get("audit",{}).get("pairs",[]):
                result=pair["results"]
                paired.append(dict(**ident,phase=f.stem,i=r["i"],id=pair["id"],before="/".join(result[0]),
                    after="/".join(result[1]) if len(result)>1 else "",kind=rr["search"]["directions"][pair["id"]] if isinstance(rr,dict) else ""))
assert len(rows)==20
table("turns.csv",events)
table("feedback.csv",rows)
if paired:table("contrasts.csv",paired)
write("origins.json",source)
