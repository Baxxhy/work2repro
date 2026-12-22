"""Check both generated sets before running any reference or control evaluation."""
import datetime, hashlib, json
from pathlib import Path

def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def read(path):
    return json.loads(path.read_text())

ids=dict(line.split() for line in Path("SpecTrace/lite10.tsv").read_text().splitlines() if line.strip())
assert len(ids)==10
for g in map(Path,["trace-gold","trace-mutant"]):
    out=sorted(g.glob("runs/*/baseline_output/*/*.json"))
    assert len(out)==10 and {read(f)["instance_id"] for f in out}==set(ids)
    files=list(out)
    for f in out:
        d=read(f)
        name=d["instance_id"]
        sid=ids[name]
        p=g/"raw"/(name+"_"+sid)
        assert d["model"]=="gpt-6-luna"
        if sid not in d["certificates"]:
            print(name,"no certificate",flush=True)
            continue
        assert d["certificates"][sid]["code"]==(p/"final.py").read_text()
        assert json.loads(d["raw_output"])["certificates"][sid]["code"]==(p/"final.py").read_text()
        files.append(p/"final.py")
        for req in p.glob("*/request.json"):
            if (req.parent/"answer.json").exists():
                model=json.loads((req.parent/"rpc.log").read_text().splitlines()[0])
                assert model==dict(model="gpt-6-luna",reasoningEffort="medium")
    lines="".join(f"{digest(f)}  {f}\n" for f in files)
    manifest=Path(str(g)+".submissions")
    if not manifest.exists():
        manifest.write_text(lines)
    assert manifest.read_text()==lines
    print(g,len(files)-len(out),"certificates",digest(manifest))
print(datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=8))).isoformat())
