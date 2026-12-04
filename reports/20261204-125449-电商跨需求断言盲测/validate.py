import json,re,subprocess,sys
from pathlib import Path
p=Path(__file__).resolve().parent
app=Path(sys.argv[1])
rows=[]
for idx,r in enumerate(json.loads((p/"locations.json").read_text()),1):
    locator=r["path"]+":"+str(r["line"])
    command="cd repo && php vendor/bin/behat --suite="+r["suite"]+" --format=progress "+locator
    job=subprocess.run([sys.executable,str(app/"run.py"),command],capture_output=True,text=True,timeout=600)
    out=job.stdout+job.stderr
    (p/f"private-{idx}.log").write_text(out)
    summary=[s for s in out.splitlines() if re.match(r"^\d+ (scenarios?|steps?)\b",s)]
    rows.append(dict(index=idx,**r,exit=job.returncode,summary=summary,accepted=job.returncode==0 and "1 scenario (1 passed)" in summary))
    (p/"native.json").write_text(json.dumps(rows,indent=2))
    print(idx,job.returncode,summary,flush=True)
