"""Run from the private experiment directory. Export structural evidence only."""
import csv, json, hashlib
from pathlib import Path
from collections import Counter
from statistics import mean

def read(p,default=None):
    return json.loads(p.read_text()) if p.exists() else default

def digest(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()

def table(stem,rows):
    if not rows:return
    with (dest/(stem+".csv")).open("w") as f:
        w=csv.DictWriter(f,lineterminator="\n",fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)

dest=Path("export")
dest.mkdir(exist_ok=True)
pairs=[line.split() for line in Path("SpecTrace/lite10.tsv").read_text().splitlines()]
rows,stats,history,interventions,executions,traffic=[],[],[],[],[],[]
for group in ["ordinary-gold","trace-gold","ordinary-mutant","trace-mutant"]:
    root=Path("release")/group if group.startswith("trace") else Path(group)
    runs=list(root.glob("runs/*"))
    if not runs:continue
    run,=runs
    meta=read(run/"run_metadata.json")
    assert meta["stage2_reference_state"]==group.split("-")[1]
    assert meta["harness_form"]=="factory_oracle" and meta["control_arm_k"]==3
    summary=read(run/"eval_reports/summary.json")
    outcomes={}
    if summary:
        assert summary["counts"]["certs"]==10
        for line in (run/"differential/all_results.jsonl").read_text().splitlines():
            d=json.loads(line)
            outcomes[d["instance_id"]]=d["per_spec"]
        view={k:summary[k] for k in ("counts","detection_rate","sound_cert_rate","unsound_certs","gold_firing_rate","cross_firing_rate")}
        view["edge_depth"]=summary["metric_A"]["edge_depth"]
        view["sha256"]=digest(run/"eval_reports/summary.json")
        (dest/(group+".json")).write_text(json.dumps(view,indent=2))
    for f in sorted(run.glob("proof_results/**/*.json")):
        pr=read(f)
        if "target_state" not in pr:continue
        marker="__FACTORY_ORACLE_DRIVER_RESULT__"
        payload=pr.get("proof_output","")
        try:
            details=json.loads(payload.rsplit(marker,1)[-1].splitlines()[0]) if marker in payload else {}
        except (ValueError,IndexError):details={}
        executions.append(dict(group=group,repo=pr["instance_id"].split(".")[0],spec=pr["spec_id"],state=pr["target_state"],
            control=pr.get("control_spec_id"),kind=pr["kind"],code=pr["exit_code"],triggered=pr["triggered"],error=bool(pr["error"]),cases=details.get("cases_run"),first=details.get("first_failure_index"),truncated=details.get("cases_truncated_by_budget"),sha256=digest(f)))
    for iid,sid in pairs:
        repo=iid.split(".")[0]
        case=dict(group=group,repo=repo,spec=sid)
        raw=root/"raw"/(iid+"_"+sid)
        totals=Counter()
        for req in sorted(raw.glob("*/request.json")):
            draft=group.startswith("trace") and (Path(group)/"raw"/raw.name/req.parent.name/"request.json").exists()
            r=read(req)
            role=r["role"]
            events=read(req.parent/"events.json",[])
            usage=events[-1]["usage"] if events else {}
            log=req.parent/"rpc.log"
            auth=json.loads(log.read_text().splitlines()[0]) if log.exists() and log.stat().st_size else {}
            if auth:assert auth==dict(model="gpt-6-luna",reasoningEffort="medium")
            if role.startswith("oracle") or role=="requirement":
                assert not (set(r["data"])-{"project","spec","case_contract","properties","api","diagnostics","rules","support","judge"})
            totals.update({k:v or 0 for k,v in usage.items()})
            traffic.append(dict(**case,call=req.parent.name,draft=draft,confirmed=bool(auth),input=usage.get("input_tokens"),output=usage.get("output_tokens"),
                cached=usage.get("cached_input_tokens"),answer=(req.parent/"answer.json").exists(),sha256=digest(req)))
        if totals:assert totals==Counter(read(raw/"cost.json"))
        if group.startswith("trace"):
            chosen=read(raw/"chosen.json",{})
            decision=read(raw/"decision.json",{})
            props=read(raw/"01-requirement/answer.json",{}).get("properties",[])
            for p in sorted(list(raw.glob("witness*.json"))+list(raw.glob("expanded*.json"))):
                data=read(p)
                selected=p.stem==(("expanded" if chosen.get("expanded") else "witness")+str(chosen.get("step")))
                history.append(dict(**case,version=p.stem,selected=selected,rules=" ".join(t["rule"] for t in props),
                    n=len(data["rows"]),input_errors=sum("error" in r for r in data["rows"]),raised=sum("raised" in r for r in data["rows"]),
                    met=" ".join(sorted({h for r in data["rows"] for h in r["hits"]})),missing=" ".join(data["missing"]),sha256=digest(p)))
            if decision:
                a=raw/("audit%d.json"%decision["attempt"])
                entries=read(a)
                revision=read(raw/"revision.json")
                for idx,entry in enumerate(revision or entries):
                    for e in entry.get("edits",[]):
                        interventions.append(dict(**case,i=idx,property=e["pid"],field=e["field"],direction=e["direction"],was_valid=e["was_valid"],
                            before=e["outcomes"][0],after=e["outcomes"][-1],adopted=decision["accepted"]))
                stats.append(dict(**case,properties=len(props),permitted=sum(bool(v) for v in decision["permissions"].values()),n=len(entries),
                    errors=sum("error" in e for e in entries),active=sum(bool(e.get("base")) for e in entries),edits=sum(len(e.get("edits",[])) for e in entries),
                    revised=bool(revision),adopted=decision["accepted"],sha256=digest(a)))
        if not summary:continue
        o=outcomes[iid][sid]
        key=iid+"::local_codex_gpt-6-luna::"+sid
        edge=summary["metric_A"]["per_spec"].get(key,{}).get("edge_coverage_pct")
        cross=key in summary["negative_controls"]["cross_spec_firing_certs"]
        cert=raw/"final.py"
        if o["has_certificate"]:
            submitted=read(next(run.glob("baseline_output/*/"+iid+"_"+sid+".json")))["certificates"][sid]["code"]
            assert submitted==cert.read_text()
        rows.append(dict(**case,gold=o["gold_kind"],mutant=o["mutant_kind"],control_alarm=int(cross),
            faithful=int(bool(o["valid_cert"]) and not cross),detect=int(o["missed"] is False),false_alarm=int(o["gold_firing"] is True or cross),
            edge=edge,input=totals["input_tokens"],output=totals["output_tokens"],cached=totals["cached_input_tokens"],sha256=digest(cert) if cert.exists() else ""))
table("tasks",rows)
table("calls",traffic)
table("witness",history)
table("audit",stats)
table("edits",interventions)
table("arms",executions)
