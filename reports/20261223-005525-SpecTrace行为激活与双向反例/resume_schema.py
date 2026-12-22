"""Run from release/. Save every rejected record, check unaffected submissions byte for byte."""
import subprocess, json, shutil, hashlib, sys
from pathlib import Path
g=Path("trace-"+sys.argv[1])
original=g/"schema-original"
original.mkdir()
files=list(g.glob("runs/*/baseline_output/*/*.json"))
assert len(files)==10 and not list(g.glob("runs/*/proof_results/**/*.json"))
def digest(f):return hashlib.sha256(f.read_bytes()).hexdigest()
fixed={}
for p in files:
    raw=g/"raw"/p.stem
    if not (raw/"error.txt").exists() or "Invalid schema for response_format" not in (raw/"error.txt").read_text():
        fixed[p]=digest(p)
        continue
    assert "Invalid schema for response_format" in json.loads(p.read_text())["raw_output"]
    assert not list(raw.glob("*-oracle/answer.json")) and not list(raw.glob("*-oracle/events.json"))
    assert not (raw/"final.py").exists()
    print("Repair schema",g,p.stem,flush=True)
    shutil.move(str(p),original/p.name)
    shutil.move(str(raw),original/raw.name)
if len(fixed)<10:
    subprocess.run(["bash","SpecTrace/restore.sh","trace",sys.argv[1],"2"],check=True)
assert all(digest(f)==v for f,v in fixed.items())
assert all(f.exists() for f in files)
print("Verified preserved",len(fixed),flush=True)
