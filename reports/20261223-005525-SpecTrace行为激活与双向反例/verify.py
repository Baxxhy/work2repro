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
    laws=data("properties")
    edits=data("edits")
    key=lambda r: (r["group"],r["repo"],r["property"])
    records=data("records")
    assert sum(int(r["pair_count"]) for r in records)==len(edits)
    assert sum(r["final"] in ("pass","reject") for r in records)==sum(int(p["final_executed"]) for p in laws)
    assert all(c["confirmed"]=="True" and (c["input"] or c["schema_rejected"]=="True" or c["prompt_rejected"]=="True") for c in data("calls"))
    print("unreported usage on prompt rejection",sum(c["prompt_rejected"]=="True" for c in data("calls")))
    print("unreported usage on schema rejection",sum(c["schema_rejected"]=="True" for c in data("calls")))
    pairs={key(p):p for p in laws}
    assert len(pairs)==len(laws)
    assert sum(int(a["properties"]) for a in data("audit"))==len(laws)
    assert len({(key(e),e["i"],e["direction"]) for e in edits})==len(edits)
    for e in edits:
        p=pairs[key(e)]
        assert not p["excluded"] and p["supported"]=="True"
        assert p["accepted"]==e["adopted"]
        assert e["after"]==(e["before"] if p["accepted"]!="True" else e["candidate"])
        if e["direction"]=="allowed":
            assert e["reason"]=="permission" and e["original_valid"]=="True"
        if e["before"] in ("accept","kill"): assert e["before"]==e["after"]
    for a in data("audit"):
        if int(a["repairs"]): assert a["validation_hash"]
    chosen=[r for r in data("witness") if r["selected"]=="True"]
    assert len(set(map(key,chosen)))==len(chosen)
    for r in data("witness"):
        n=[int(r[k]) for k in ("n","pre","focus","activated","observed")]
        assert n==sorted(n,reverse=True)
        assert bool(n[-1]) != bool(r["missing"])
    assert sum(bool(r["sha256"]) for r in tasks)==sum(r["failed"]=="False" for r in data("audit"))
    print("witnesses per channel",Counter((r["channel"],bool(int(r["observed"]))) for r in chosen))
    print("executed properties",sum(bool(int(r["final_executed"])) for r in laws))
    print("return value of helper evidence",sum(bool(int(r["helper_calls"])) for r in records))
    print("replayed pairs with shared field",len({(key(e),e["i"]) for e in edits}))
    for step in ("pre","focus","activated","observed"):
        print(step,sum(int(r[step])>0 for r in chosen),"/",len(laws))
    print("status",Counter((r["group"],r["gold"],r["mutant"],r["control_alarm"]) for r in tasks))
    print("audit", {k:sum(int(p[k]) for p in laws) for k in "eligible activated observed executed skipped error wrong final_executed".split()})
    print("review",Counter((p["supported"],p["excluded"],p["invalid"]) for p in laws))
    print("replay",Counter((e["group"],e["before"],e["after"]) for e in edits))
    print("method",Counter(e["reason"] for e in edits))
    print("repairs", [(p["group"],p["repo"],p["property"]) for p in laws if p["accepted"]=="True"])
    with (D/"summary.csv").open("w") as f:
        w=csv.DictWriter(f,lineterminator="\n",fieldnames=list(lines[0]))
        w.writeheader()
        w.writerows(lines)
if __name__=="__main__":check()
