"""Recompute all published rates and stage counts from the redacted tables."""
import csv, json, math, statistics, hashlib
from pathlib import Path
from collections import Counter
D=Path(__file__).resolve().parent

def data(name):
    with (D/(name+".csv")).open() as f:return list(csv.DictReader(f))
def same(x,y):
    assert math.isclose(x,y,abs_tol=1e-7),(x,y)
def check():
    tasks=data("tasks")
    assert len(tasks)==20
    expected={(i.split(".")[0],s) for i,s in [line.split() for line in (D/"lite10.tsv").read_text().splitlines()]}
    assert len(expected)==10
    lines=[]
    for group in ["trace-gold","trace-mutant"]:
        summary=json.loads((D/(group+".json")).read_text())
        def subset(name):return [t for t in data(name) if t["group"]==group]
        g=subset("tasks")
        calls=subset("calls")
        assert {(t["repo"],t["spec"]) for t in g}==expected and len(g)==10
        for t in g:
            for key in ("input","output","cached"):
                assert int(t[key])==sum(int(c[key] or 0) for c in calls if c["repo"]==t["repo"])
            arms=[r for r in subset("arms") if r["repo"]==t["repo"]]
            if t["sha256"]:
                for state in ("gold","mutant"):
                    assert [r["kind"] for r in arms if r["state"]==state]==[t[state]]
                assert 1<=sum(r["state"]=="control" for r in arms)<=3
            else:assert not arms
        def total(key):return sum(int(r[key]) for r in g)
        for a,b in [("faithful","sound_cert_rate"),("detect","detection_rate")]:same(total(a)/10,summary[b])
        same(total("false_alarm")/10,summary["unsound_certs"]["unsound_cert_rate"])
        edges=[float(t["edge"]) for t in g if t["edge"]]
        same(statistics.mean(edges),summary["edge_depth"]["mean"])
        assert len(edges)==summary["edge_depth"]["n"]
        lines.append(dict(group=group,faithful=total("faithful"),detected=total("detect"),false_alarm=total("false_alarm"),
            edge_n=len(edges),edge_mean=round(statistics.mean(edges),5),arms=len(subset("arms")),calls=len(calls),
            unconfirmed=sum(c["confirmed"]!="True" for c in calls),unknown_usage=sum(not c["input"] for c in calls),
            input=total("input"),cached=total("cached"),output=total("output"),tokens=total("input")+total("output")))
        print(lines[-1])
    def save(name,rows):
        with (D/(name+".csv")).open("w") as f:
            w=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator="\n")
            w.writeheader()
            w.writerows(rows)
    save("summary",lines)
    key=lambda t:(t["group"],t["repo"])
    old={key(t):t for t in data("v3")}
    prior={(r["group"],r["repo"],r["state"],r["control"]):r for r in data("v3-arms")}
    now={(r["group"],r["repo"],r["state"],r["control"]):r for r in data("arms")}
    assert len(now)==len(prior)==78 and now.keys()==prior.keys()
    observed={(r["group"],r["task"].split(".")[0]):r for r in data("feedback")}
    assert set(old)==set(observed)==set(map(key,tasks))
    paired=[]
    for t in tasks:
        k=key(t)
        v=old[k]
        r=observed[k]
        assert t["spec"]==v["spec"]
        assert t["sha256"]==r["final_sha"] and v["sha256"]==r["v3_sha"]
        assert (t["sha256"]==v["sha256"])==bool(int(r["unchanged"]))
        assert r["v3"]==r["start"]
        assert len(r["v3"])==len(r["final"])
        ident=dict(group=t["group"],repo=t["repo"],spec=t["spec"])
        pair=dict(**ident,changed=1-int(r["unchanged"]))
        for name in ("faithful","detect","false_alarm","gold","mutant","control_alarm","edge"):
            pair["old_"+name]=v[name]
            pair["new_"+name]=t[name]
        for field in ("faithful","detect","false_alarm"):
            pair["delta_"+field]=int(t[field])-int(v[field])
        for state in ("gold","mutant"):
            pair["prior_first_"+state]=prior[k+(state,"")]["first"]
            pair["current_first_"+state]=now[k+(state,"")]["first"]
        pair["old_tokens"]=int(v["input"])+int(v["output"])
        pair["extra_tokens"]=int(t["input"])+int(t["output"])
        paired.append(pair)
    save("paired",paired)
    turns=data("turns")
    assert len(turns)==len(data("calls"))
    assert {t["request"] for t in turns}=={t["sha256"] for t in data("calls")}
    assert all(t["model"]=="gpt-6-luna" and t["reasoningEffort"]=="medium" and t["answer"] for t in turns)
    print("turns",len(turns),"first",sum(int(r["initial"]) for r in turns))
    for phase in ("0","1"):
        print("checkpoint" if phase=="1" else "continuation",
              sum(int(t["input_tokens"])+int(t["output_tokens"]) for t in turns if t["initial"]==phase))
    print("changed",sum(t["changed"] for t in paired))
    for measure in ("faithful","detect","false_alarm"):
        print(measure,Counter(t["delta_"+measure] for t in paired))
    for field in ("v3","scenario","final"):
        print(field,Counter("".join(t[field] for t in observed.values())))
    print("index transitions",Counter((i,j) for t in observed.values() for i,j in zip(t["v3"],t["final"])))
    print("pass-only contrast replay",Counter(c["before"] for c in data("contrasts") if c["phase"]=="attack"))
    for g in ("trace-gold","trace-mutant"):
        manifest=(D/(g+".submissions")).read_bytes()
        assert hashlib.sha256(manifest).hexdigest() in (D/"frozen.txt").read_text()
        for r in tasks:
            if r["group"]==g:assert r["sha256"] in manifest.decode()
    print("paired proof records, versions and cost verified")

if __name__=="__main__":
    check()
