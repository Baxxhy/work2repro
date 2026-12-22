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
    key=lambda r:(r["group"],r["repo"])
    by={key(r):r for r in data("audit")}
    assert set(by)==set(map(key,tasks))
    for w in data("witness"):
        a,b,c,d=(int(w[k]) for k in ("cases","stimulus","active","observed"))
        assert a>=b>=c>=d and bool(w["gap"])==(d==0)
    edits=data("edits")
    records=data("records")
    assert len(edits)==sum(int(r["pairs"]) for r in records)
    quoted={(key(c),c["contrast"],c["kind"]) for c in data("contrasts")
            if c["selected"]=="True" and c["quoted"]=="True"}
    assert all((key(e),e["contrast"],e["direction"]) in quoted for e in edits)
    def verdicts(e,prefix=""):
        a,b=e[prefix+"good"],e[prefix+"other"]
        expected=("pass","reject" if e["direction"]=="violation" else "pass")
        return ["ok" if v==ex else "skip" if v=="skip" else "error" if v.startswith("error") else
                "weak" if v=="pass" else "strong" for v,ex in zip((a,b),expected)]
    for t,a in by.items():
        for phase,field in (("scenario","scene"),("debug","final")):
            ws=[w for w in data("witness") if key(w)==t and w["phase"]==phase and w["selected"]=="True"]
            assert len(ws)==int(a["goals"]) or a["failed"]=="True"
            assert sum(not w["gap"] for w in ws)==int(a[field] or 0)
        comp=[e for e in edits if key(e)==t and e["phase"]=="revision"]
        if a["accepted"]=="True":
            def bad(prefix):
                return {(e["i"],e["j"],n) for e in comp for n,v in enumerate(verdicts(e,prefix)) if v!="ok"}
            assert bad("revised_")<bad("")
        for phase in ("draft","final"):
            group=[e for e in edits if key(e)==t and e["phase"]==phase]
            issues=Counter(v for e in group for v in verdicts(e))
            a[phase+"_pairs"]=len(group)
            for k in ("weak","strong","skip","error"):
                a[phase+"_"+k]=issues[k]
    save("mechanism",list(by.values()))
    for g in ["trace-gold","trace-mutant",None]:
        batch=[r for r in by.values() if not g or r["group"]==g]
        keys="goals initial scene final first_errors scene_errors debug_errors final_errors cases draft_pairs draft_weak draft_strong draft_skip draft_error final_pairs final_weak final_strong final_skip final_error".split()
        print(g,{k:sum(int(r[k] or 0) for r in batch) for k in keys})
        print("changed scenes",sum(int(r["debug_step"] or 0)>0 for r in batch),
              "complete",sum(r["final"]==r["goals"] for r in batch),
              "revised",[(r["repo"],r["accepted"]) for r in batch if r["proposed"]=="True"])
        for phase in ("draft","final"):
            rec=[r for r in records if r["phase"]==phase and (not g or r["group"]==g)]
            print(phase, Counter(r["status"] for r in rec),Counter(r["actual"] for r in rec),
                  "generation issues",Counter(r["problem"] for r in rec if r["problem"]))
            subset=[e for e in edits if e["phase"]==phase and (not g or e["group"]==g)]
            print("unique unordered field changes within input",len({(key(e),e["i"],e["fingerprint"]) for e in subset}))
            print(Counter((e["direction"],*verdicts(e)) for e in subset),"instances",len(set(map(key,subset))))
    print("initial responses reused",sum(int(a["reused_tokens"]) for a in by.values()))
    print("initial pairs",sum(int(a["initial_final_pairs"]) for a in by.values()))
    print("search attempts",Counter(a["searches"] for a in by.values()))
    print("proposal counts",Counter((a["attempt"],a["kind"],a["quoted"],int(a["emitted"])>0) for a in data("contrasts")))
    print("model calls",Counter(c["role"] for c in data("calls")))
    print("official",Counter((r["state"],r["kind"]) for r in data("arms")))
if __name__=="__main__":check()
