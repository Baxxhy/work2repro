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
            if role.startswith("oracle") or role=="requirement":
                assert not (set(r["data"])-{"project","spec","case_contract","properties","errors"})
            if role=="oracle":
                assert set(r["data"])=={"project","spec","case_contract","properties"}
                assert r["data"]["properties"]==read(raw/"contract.json")
            if role=="requirement":
                assert set(r["data"])=={"project","spec","case_contract","errors"}
            totals.update({k:v or 0 for k,v in usage.items()})
            traffic.append(dict(**case,call=req.parent.name,confirmed=bool(auth),schema_rejected=err.exists() and "Invalid schema for response_format" in err.read_text(),prompt_rejected=err.exists() and "Invalid prompt:" in err.read_text(),input=usage.get("input_tokens"),output=usage.get("output_tokens"),
                cached=usage.get("cached_input_tokens"),answer=(req.parent/"answer.json").exists(),sha256=digest(req)))
        if totals:assert totals==Counter(read(raw/"cost.json"))
        chosen=read(raw/"chosen.json",{})
        decision=read(raw/"decision.json",{})
        props=read(raw/"contract.json",[])
        draft=read(raw/"draft.json",{})
        versions=sorted(raw.glob("witness*.json"))
        for path in versions:
            samples=read(path)
            for p in props:
                k=p["id"]
                pool=[r.get("props",{}).get(k,{}) for r in samples["rows"]]
                steps={}
                for name in ("pre","focus","activated","observed"):
                    pool=[r for r in pool if r.get(name)]
                    steps[name]=len(pool)
                missing=samples["missing"].get(k,"")
                assert bool(steps["observed"])==(not missing)
                history.append(dict(**case,version=path.stem,selected=path.stem=="witness"+str(chosen.get("step")),
                    property=k,channel=p["channel"],field=p["field"],op=p["op"],n=len(samples["rows"]),
                    **steps,missing=missing,sha256=digest(path)))
        a=raw/"audit.json"
        entries=read(a,[])
        for p in props:
            k=p["id"]
            is_selected=k in decision.get("selected",[])
            group_rows=[r.get("props",{}).get(k,{}) for r in entries]
            cnt=Counter()
            for r,detail in zip(entries,group_rows):
                if draft.get(k,{}).get("excluded"):continue
                trace=r.get("trace",{})
                events=trace.get("events",{})
                dispatch=events.get(p["method"],[]) if p["channel"]=="protocol" else []
                records.append(dict(**case,i=r["i"],property=k,setup_error="error" in r,
                    returned=trace.get("returned"),calls=len(dispatch),declined=dispatch.count("NotImplemented"),
                    helper_calls=sum(v for key,v in events.items() if key.startswith("call:")),
                    pre=detail.get("pre"),focus=detail.get("focus"),activated=detail.get("activated"),
                    observed=detail.get("observed"),truth=detail.get("truth"),draft=detail.get("before"),
                    final=detail.get("canonical" if is_selected else "before"),error=detail.get("error"),
                    pair_count=len(detail.get("edits",[])),sha256=hashlib.sha256(json.dumps(r,sort_keys=True).encode()).hexdigest()))
                cnt["observed"]+=bool(detail.get("observed"))
                cnt["eligible"]+=bool(detail.get("pre"))
                cnt["activated"]+=bool(detail.get("activated"))
                cnt["executed"]+=detail.get("before") in ("pass","reject")
                cnt["skipped"]+=detail.get("before")=="skip"
                cnt["error"]+=("error" in detail or detail.get("before","").startswith("error"))
                cnt["wrong"]+=detail.get("truth") is False
                cnt["final_executed"]+=detail.get("canonical" if is_selected else "before") in ("pass","reject")
                for e in detail.get("edits",[]):
                    interventions.append(dict(**case,i=r["i"],property=k,field=e["field"],direction=e["direction"],
                        reason=e["reason"],original_valid=e["original_valid"],before=e["tag"],
                        candidate=e["after"],adopted=is_selected,after=e["after"] if is_selected else e["tag"]))
            laws.append(dict(**case,property=k,field=p["field"],channel=p["channel"],op=p["op"],
                reviewed=k in draft,supported=draft.get(k,{}).get("supported"),excluded=draft.get(k,{}).get("excluded",""),
                invalid=draft.get(k,{}).get("invalid",False),proposed=k in decision.get("proposals",{}),accepted=is_selected,
                **{z:cnt[z] for z in "eligible activated observed executed skipped error wrong final_executed".split()},
                contract_hash=digest(raw/"contract.json")))
        stats.append(dict(**case,properties=len(props),versions=len(versions),chosen=chosen.get("step"),
            n=len(entries),errors=sum("error" in e for e in entries),repairs=len(decision.get("selected",[])),
            failed=(raw/"error.txt").exists(),audit_hash=digest(a) if a.exists() else "",
            validation_hash=digest(raw/"verified.json") if (raw/"verified.json").exists() else ""))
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
table("properties",laws)
table("records",records)
