"""Audit recorded outcomes, not ground-truth correctness of natural language interpretation."""
import argparse
from collections import Counter
import csv
from hashlib import sha256
from io import StringIO
import json
from pathlib import Path

D = Path(__file__).resolve().parent
RAW = D/"核验摘录-12-23.json"
SCORES = D/"逐题对照-12-23.csv"
LABELS = D/"逐条诊断-12-23.csv"
REPLAY = D/"单题交叉回放-12-23.json"
read = lambda p: json.loads(p.read_text(encoding="utf-8"))
digest = lambda p: sha256(p.read_bytes()).hexdigest()


def extract(root):
    sg = root/"20261223-111000-SpecTraceNext双参考十题"
    te = root/"20261222-020545-规约盲配与成对反例双基准"
    bundle = read(sg/"remote_bundle.json")
    runs = read(sg/"per_spec_official.json")
    official = read(sg/"official_summaries.json")
    files = [sg/p for p in ["remote_bundle.json","per_spec_official.json","official_summaries.json",
                            "tasks.csv","src/design2_verify.py","src/sandbox.py"]]
    files += [te/p for p in [".scores/1227-000.json",".runs/1227-000/draft.py",".cache/input.json"]]
    table = {(r["group"],r["instance_id"],r["spec"]):r for r in csv.DictReader((sg/"tasks.csv").open())}
    rows, labels = [], []
    for iid, spec in bundle["tasks"]:
        for ref in ("gold","mutant"):
            key = iid+"_"+spec
            row = dict(task=key, ref=ref)
            for v in ("h0","v2"):
                group = v+"_"+ref
                record = runs[group][iid]["per_spec"][spec]
                source = bundle[group]["per_task"][key]
                tr = table[group,iid,spec]
                ctrl = any(x.startswith(iid+"::") and x.endswith("::"+spec)
                           for x in official[group]["negative_controls"]["cross_spec_firing_certs"])
                assert int(ctrl) == int(tr["ctrl_alarm"])
                row[v] = dict(gold=record["gold_kind"], mutant=record["mutant_kind"], ctrl_alarm=ctrl,
                              faithful=int(tr["faithful"]), fa=int(tr["false_alarm"]), detected=int(tr["detect"]),
                              changed=int(tr["changed"]), sha=tr["sha256"])
                assert row[v]["sha"] == (source["final_sha256"] or "")
            d2 = source["d2_summary"]
            for z in d2.get("reliable_counterexamples",[]):
                item = z["item"]
                label = {k:z[k] for k in ("item_id","diagnosis","ref_behavior","cand_behavior")}
                label.update(task=key,ref=ref,source=item["source"],ref_status=item["ref_status"],
                             cand_status=item["cand_status"])
                if "mypy" in key:
                    for side in ("ref","cand"):
                        label[side+"_result"] = [c.get("ret_repr") for c in item[side+"_target_calls"]]
                    if z["item_id"]=="falsey_mismatch_cert_1":
                        label.update(requirement=z["spec_quote"],args=item["input"]["args"])
                labels.append(label)
            if row["v2"]["changed"]:
                gate = d2["gate"]
                row["gate"] = {k:gate[k] for k in ("h0_ref","h1_ref","fixed","details")}
            rows.append(row)
    te_scores = read(files[-3])["draft"]
    src = files[-2].read_text()
    req = read(files[-1])["1227-000"]["text"]
    assert 'return y == {}' in src and '"default": None' in src and "db.sqlite3" in req
    return dict(sources={str(p.relative_to(root)):digest(p) for p in files}, rows=rows,labels=labels,
                totals={g:dict(scored=s["counts"]["scorable"],faithful=s["counts"]["sound"],
                               detected=s["counts"]["detected"],fa=s["unsound_certs"]["counts"]["unsound"])
                        for g,s in official.items() if g.startswith(("h0_","v2_"))},
                te_original_decision={v:te_scores[v]["trace"]["0"]["decision"] for v in ("base","head")})


def classify(x):
    return {("passed","passed"):"均放行",("assertion","assertion"):"均拒绝",
            ("passed","assertion"):"正向区分",("assertion","passed"):"反向区分",
            (None,None):"缺交",("infra_error","infra_error"):"执行异常"}[x["gold"],x["mutant"]]


def check_label(z):
    # Necessary conditions in design2_verify.py, using the recorded judge's own classifications.
    r, c = [(z[s+"_behavior"],z[s+"_status"]) for s in ("ref","cand")]
    diag = z["diagnosis"]
    if diag=="INPUT_GAP":
        return "需查完整输入集"
    if diag=="BROKEN_CERT":
        return "执行或交付问题另列"
    ok = {"OVERCONSTRAINED_ORACLE": ("COMPLIANT","assertion_fail") in (r,c),
          "WEAK_ORACLE": ("VIOLATING","pass") in (r,c),
          "REF_MISLED": r[0]=="VIOLATING" and c[0]=="COMPLIANT" and
                        (r[1]=="pass" or c[1]=="assertion_fail")}[diag]
    return "满足必要条件" if ok else "与记录矛盾"


def table(path,rows,save):
    stream = StringIO()
    w = csv.DictWriter(stream,fieldnames=list(rows[0]),lineterminator="\n")
    w.writeheader()
    w.writerows(rows)
    if save:
        path.write_text(stream.getvalue())
    assert path.read_text()==stream.getvalue()


def verify(data,save):
    rows,labels = data["rows"],data["labels"]
    assert len({(r["task"],r["ref"]) for r in rows}) == len(rows) == 20
    assert len({r["task"].split(".")[0] for r in rows})==10
    paired, scored, out, audit = [], [], [], []
    visible = Counter()
    for r in rows:
        a,b = r["h0"],r["v2"]
        left,right = classify(a),classify(b)
        if right not in ("缺交","执行异常"):
            scored.append(right)
            visible[b[r["ref"]],b["faithful"]] += 1
            if left not in ("缺交","执行异常"):
                paired.append((left,right,a["faithful"],b["faithful"],a["fa"],b["fa"]))
        out.append(dict(项目=r["task"].split(".")[0],需求=r["task"].split("_")[-1],可见参考=r["ref"],
                        初稿=left,修订后=right,可见版本实测=b[r["ref"]] or "missing",
                        初稿忠实=a["faithful"],修订后忠实=b["faithful"],
                        修订后合规对照触发=int(b["ctrl_alarm"]),修订后误报=b["fa"],采纳改动=b["changed"]))
    for g,t in data["totals"].items():
        stage,ref = g.split("_")
        sample = [r[stage] for r in rows if r["ref"]==ref]
        assert len(sample)==10
        assert sum(classify(x) not in ("缺交","执行异常") for x in sample)==t["scored"]
        assert all(sum(x[k] for x in sample)==t[k] for k in ("faithful","detected","fa"))
    assert Counter(scored)=={"均放行":9,"均拒绝":4,"正向区分":2,"反向区分":1}
    assert visible=={("passed",1):1,("passed",0):10,("assertion",1):1,("assertion",0):4}
    print("Visible version vs official faithfulness",dict(visible))
    assert len(paired)==15 and all(a==b and f==g and x==y for a,b,f,g,x,y in paired)
    assert sum(x[2] for x in paired)==2
    assert sum(r["v2"]["changed"] for r in rows)==2
    print("SG V2",len(scored),"/20",dict(Counter(scored)),"paired unchanged",len(paired),"faithful 2 -> 2")
    for z in labels:
        audit.append(dict(项目=z["task"].split(".")[0],可见参考=z["ref"],记录=z["item_id"],
                          原诊断=z["diagnosis"],参考行为=z["ref_behavior"],参考执行=z["ref_status"],
                          候选行为=z["cand_behavior"],候选执行=z["cand_status"],核验=check_label(z)))
    verdicts=Counter(r["核验"] for r in audit)
    projects=Counter(r["项目"] for r in audit if r["核验"]=="与记录矛盾")
    assert verdicts=={"需查完整输入集":2,"执行或交付问题另列":5,"满足必要条件":1,"与记录矛盾":10}
    assert projects=={"python__mypy":9,"mwaskom__seaborn":1}
    direct=[z for z in labels if z["diagnosis"] not in ("INPUT_GAP","BROKEN_CERT")]
    assert len({(z["task"],z["ref"]) for z in direct})==3
    assert sum(check_label(z)=="与记录矛盾" for z in direct if z["source"]!="candidate_witness")==7
    assert sum(z["source"]!="candidate_witness" for z in direct)==8
    print("V2 labels",dict(verdicts),"inconsistent",dict(projects))
    table(SCORES,out,save)
    table(LABELS,audit,save)
    obs=read(REPLAY)["observations"]
    assert len(obs)==6
    assert [(x["version"],x["old_accept"],x["clause_accept"]) for x in obs if x["scenario"]=="none"]==[
        ("Base",True,False),("Head",False,True)]
    for x in obs:
        if x["scenario"]=="none":
            assert data["te_original_decision"][x["version"].lower()]==x["old_accept"]==x["empty"]
        if x["scenario"]=="omitted":
            assert x["empty"]==(x["version"]=="Base") and x["old_accept"] is None
        assert x["clause_accept"] == (x["version"]=="Head" or x["scenario"]=="explicit")
    print("TE 1227-000: two versions, three scenarios, archived decisions reproduced")


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--sources",type=Path,help="path to local diagnostics to compare or extract")
    parser.add_argument("--save",action="store_true")
    args=parser.parse_args()
    if args.save and not args.sources:
        parser.error("--save requires --sources")
    if args.sources:
        data=extract(args.sources)
        if args.save:
            RAW.write_text(json.dumps(data,ensure_ascii=False,indent=2)+"\n")
        assert data==read(RAW)
    verify(read(RAW),args.save)
