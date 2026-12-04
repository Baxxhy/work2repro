import json,re,subprocess,sys
from pathlib import Path
p=Path(__file__).resolve().parent
app=Path(sys.argv[1]);repo=app/"ws/repo"; records=[]
for idx in (1,9,11):
    loc=json.loads((p/"locations.json").read_text())[idx-1]
    gold=json.loads((p/"gold.json").read_text())[idx-1]
    feature=repo/loc["path"]
    original=feature.read_text().splitlines()
    matches=[i for i,l in enumerate(original) if l.strip().startswith(("Scenario:","Scenario Outline:")) and i>=loc["line"]]
    end=matches[0] if matches else len(original)
    begin=next(i for i in range(loc["line"],end) if original[i].strip().startswith("Then "))
    preds=iter(json.loads((p/f"pred-{idx:02}.json").read_text())["cents"])
    def convert(m):
        cents=next(preds)
        return ("-" if cents<0 else "")+f"${abs(cents)/100:.2f}"
    for i in range(begin,end):original[i]=re.sub(r'-?\$\d+(?:,\d{3})*(?:\.\d{2})?',convert,original[i])
    assert next(preds,None) is None
    f=feature.with_name(f"probe_125449_{idx}.feature")
    f.write_text("\n".join(original)+"\n")
    try:
        arg="cd repo && php vendor/bin/behat --suite="+loc["suite"]+" --format=progress "+str(f.relative_to(repo))+":"+str(loc["line"])
        r=subprocess.run([sys.executable,str(app/"run.py"),arg],capture_output=True,text=True,timeout=600)
        txt=r.stdout+r.stderr
        assert r.returncode==1 and "1 scenario (1 failed)" in txt,txt[-600:]
        records.append(dict(index=idx,exit=r.returncode,failed_step=[l.strip().split("  #")[0] for l in txt.splitlines() if re.match(r'^\s+(Then|And) ',l)],summary=[l for l in txt.splitlines() if re.match(r'^\d+ (steps|scenario)',l)]))
    finally:
        f.unlink()
(p/"regenerated-failures.json").write_text(json.dumps(records,indent=2))
