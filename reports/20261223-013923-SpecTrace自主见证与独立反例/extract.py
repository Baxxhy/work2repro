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
laws=[]
records=[]
for group in ["trace-gold","trace-mutant"]:
    root=Path(group)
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
            r=read(req)
            role=r["role"]
            err=req.parent/"error.txt"
            events=read(req.parent/"events.json",[])
            usage=events[-1]["usage"] if events else {}
            log=req.parent/"rpc.log"
            auth=json.loads(log.read_text().splitlines()[0]) if log.exists() and log.stat().st_size else {}
            if auth:assert auth==dict(model="gpt-6-luna",reasoningEffort="medium")
            allowed={"project","spec"}
            if role=="oracle":allowed.update(("goals","syntax"))
            if role=="oracle-contrast":allowed.add("contract")
            if role in ("oracle-search","oracle-revise"):
                allowed.update(("contract","judge","previous","feedback","retry","contrasts","request","syntax"))
            if role in ("requirement","oracle","oracle-search","oracle-revise","oracle-contrast"):
                assert set(r["data"])<=allowed
                if "contract" in r["data"]:assert r["data"]["contract"]==read(raw/"draft.json")["contract"]
                if role in ("oracle-search","oracle-revise"):
                    assert r["data"]["judge"]==read(raw/"draft.json")["judge"]
                    assert set(r["data"].get("feedback",{}))<={"issues","outcomes"}
            totals.update({k:v or 0 for k,v in usage.items()})
            traffic.append(dict(**case,call=req.parent.name,role=role,confirmed=bool(auth),
                input=usage.get("input_tokens"),output=usage.get("output_tokens"),
                cached=usage.get("cached_input_tokens"),answer=(req.parent/"answer.json").exists(),sha256=digest(req)))
        if totals:assert totals==Counter(read(raw/"cost.json"))
        plan=read(raw/"plan.json",{})
        goals=plan.get("goals",{})
        decision=read(raw/"decision.json",{})
        a=raw/"final-audit.json"
        final=read(a,[])
        stages={}
        for phase in ("scenario","debug"):
            chosen=read(raw/(phase+"-chosen.json"),{}).get("step")
            for f in sorted(raw.glob(phase+"[0-9]*.json"),key=lambda p:int(p.stem[len(phase):])):
                step=int(f.stem[len(phase):])
                d=read(f)
                selected=step==chosen
                batch=d["rows"]
                stages.setdefault(phase+"0",d)
                if selected:stages[phase]=d
                for k in goals:
                    observations=[r["witness"][k] for r in batch if k in r.get("witness",{})]
                    counts=[sum(all(t[:i]) for t in observations) for i in (1,2,3)]
                    assert bool(counts[2])==(k not in d["missing"])
                    history.append(dict(**case,phase=phase,step=step,selected=selected,goal=k,
                        cases=len(batch),errors=d["errors"],stimulus=counts[0],active=counts[1],observed=counts[2],
                        gap=d["missing"].get(k,""),sha256=digest(f)))
        def complete(which):
            if which in stages:return len(goals)-len(stages[which]["missing"])
        def err(which):return stages.get(which,{}).get("errors")
        searches=sorted(raw.glob("search[0-9].json"))
        orig=Path("../release")/group/"raw"/raw.name
        if (raw/"final.py").exists():
            for name in ["plan.json","draft.json","scenario-chosen.json"]:
                assert digest(raw/name)==digest(orig/name)
            for req in orig.glob("*/request.json"):
                assert digest(req)==digest(raw/req.relative_to(orig))
            if not decision.get("selected"):
                assert digest(raw/"final.py")==digest(orig/"final.py")
        initial_cost=read(orig/"cost.json",{})
        early=sum(len(row.get("audit",{}).get("pairs",[]))
                  for row in read(orig/"final-audit.json",[]))
        selected_search=read(raw/("search"+str(decision.get("attempt"))+".json"),{})
        directions=selected_search.get("search",{}).get("directions",{})
        revision=read(raw/"revision.json",{})
        for phase,batch in (("draft",selected_search.get("rows",[])),("revision",revision.get("rows",[])),("final",final)):
            for row in batch:
                audit=row.get("audit",{})
                real=audit.get("actual",[])
                records.append(dict(**case,phase=phase,i=row["i"],status=row["status"],actual=real[0] if real else "",
                    revised=real[1] if len(real)>1 else "",witness_error="witness_error" in row,
                    pairs=len(audit.get("pairs",[])),ignored=audit.get("ignored"),problem=audit.get("problem"),
                    sha256=hashlib.sha256(json.dumps(row,sort_keys=True).encode()).hexdigest()))
                for j,pair in enumerate(audit.get("pairs",[])):
                    k=pair["id"]
                    results=pair["results"]
                    interventions.append(dict(**case,phase=phase,i=row["i"],j=j,contrast=k,direction=directions[k],
                        fingerprint=hashlib.sha256(json.dumps([pair["path"], sorted([pair["good"],pair["other"]])]).encode()).hexdigest(),
                        original_good=pair["original_good"],good=results[0][0],other=results[0][1],
                        revised_good=results[1][0] if len(results)>1 else "",revised_other=results[1][1] if len(results)>1 else "",
                        sha256=hashlib.sha256(json.dumps(pair,sort_keys=True).encode()).hexdigest()))
        for f in searches:
            info=read(f)["search"]
            output=read(f)["rows"]
            for p in info["contrasts"]:
                laws.append(dict(**case,attempt=f.stem[-1],selected=str(decision.get("attempt"))==f.stem[-1],
                    contrast=p["id"],kind=p["kind"],emitted=sum(e["id"]==p["id"] for r in output for e in r.get("audit",{}).get("pairs",[])),quoted=p["id"] in info["directions"],sha256=digest(f)))
        stats.append(dict(**case,goals=len(goals),initial=complete("scenario0"),scene=complete("scenario"),
            final=complete("debug"),first_errors=err("scenario0"),scene_errors=err("scenario"),
            debug_errors=err("debug0"),final_errors=err("debug"),debug_step=read(raw/"debug-chosen.json",{}).get("step"),
            cases=len(final),searches=len(searches),proposed=bool(revision),accepted=decision.get("selected"),
            blind_search=(raw/"search2.json").exists(),initial_final_pairs=early,
            reused_tokens=initial_cost.get("input_tokens",0)+initial_cost.get("output_tokens",0),
            failed=(raw/"error.txt").exists(),audit_hash=digest(a) if a.exists() else "",
            validation_hash=digest(raw/"revision.json") if revision else ""))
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
table("contrasts",laws)
table("records",records)
