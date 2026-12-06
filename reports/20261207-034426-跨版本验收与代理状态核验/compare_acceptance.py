"""Compare suite-level rejection, separate witnesses, and common-interface projection."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import csv
import importlib.util
import json
from pathlib import Path
import re

ROOT=Path(__file__).resolve().parent


def read(directory,name):
    return json.loads((directory/name).read_text())


def jobs(suite):
    cases=suite["cases"]
    matches={(row["case"],row["version"]):row["passed"] for row in suite["observations"]}
    return [tuple(matches[i,v] for v in ("reference","round2","round3")) for i in range(1,len(cases)+1)]


def mini(suite):
    return [tuple(row[key]["matches"] for key in ("round7_clean","round6_clean","round7_incremental"))
            for row in suite["results"]]


def numeric(suite):
    return [tuple(row[key]["passed"] for key in ("reference2","round1","round2"))
            for row in suite["observations"]]


def summarize(task,identifier,verdicts):
    accepted=all(r[0] for r in verdicts)
    both_versions=accepted and any(not r[1] for r in verdicts) and any(not r[2] for r in verdicts)
    new=accepted and any(r[2] and not r[1] for r in verdicts)
    old=accepted and any(r[1] and not r[2] for r in verdicts)
    return {"task":task,"suite":identifier,"accepted":accepted,"rejects_both":both_versions,
            "new_witness":new,"old_witness":old,"both_witnesses":new and old}


def common_metrics(task):
    names={"binary":("3.1","3.2"),"regression":("3.3","3.4")}
    output={}
    for category,(start,end) in names.items():
        versions=[]
        for n in (1,2):
            path=task/f"environment/app/docs/spec_v{n}.md"
            source=path.read_text().split("### "+start,1)[1].split("### "+end,1)[0]
            versions.append({key:details for key,details in
                             re.findall(r"^\| `([a-z0-9_]+)` \| (.*)$",source,re.M)})
        output[category]=sorted("metrics."+m for m,text in versions[0].items() if versions[1].get(m)==text)
    return output


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("jobforge",type=Path)
    p.add_argument("minicc",type=Path)
    p.add_argument("mlreport",type=Path)
    p.add_argument("task",type=Path)
    p.add_argument("builds",type=Path)
    args=p.parse_args()
    rows=[]
    source=read(args.jobforge,"四例验收逐次回放-正式名称诊断-12-07.json")
    rows.extend(summarize("JobForge",identifier,jobs(suite)) for identifier,suite in source.items())
    source=read(args.minicc,"盲验逐次执行-12-07.json")
    not_oracle_valid={str(r["suite"]) for r in read(args.minicc,"官方参考对生成用例的交叉核验-12-07.json")
                      if not r["official_matches_expectation"]}
    rows.extend(summarize("MiniCC",identifier,
                          [(False,old,new) for _,old,new in mini(suite)]
                          if identifier in not_oracle_valid else mini(suite))
                for identifier,suite in source.items())
    source=read(args.mlreport,"mlreport盲验逐次结果-12-07.json")
    rows.extend(summarize("mlreport",identifier,numeric(suite)) for identifier,suite in source.items())
    schema=common_metrics(args.task)
    assert {"metrics.auc_roc","metrics.accuracy"} <= set(schema["binary"])
    assert "metrics.smape" not in schema["regression"] and "metrics.mape" not in schema["regression"]
    module=importlib.util.spec_from_file_location("mlreport_scorer",args.mlreport/"score_mlreport.py")
    scorer=importlib.util.module_from_spec(module)
    module.loader.exec_module(scorer)
    compatible=[]
    for identifier,suite in source.items():
        for i,c in enumerate(suite["cases"],1):
            checks={k:v for k,v in c["expect"].items() if k in schema[c["task"]]}
            if checks:
                compatible.append((identifier,i,c,checks,suite["observations"][i-1]))

    def trial(item):
        identifier,i,case,expected,recorded=item
        original=[scorer.verdict(recorded[v],expected) for v in scorer.VERSIONS]
        changes=[]
        for version in scorer.VERSIONS:
            observed=scorer.observe(args.builds/version/"mlreport",scorer.manifest(case),None)
            changes.append(scorer.verdict(observed,expected))
        return {"suite":identifier,"case":i,"unchanged_expectation":expected,"bootstrap":case["bootstrap"],
                "same_command":original,"shared_command":changes}

    with ThreadPoolExecutor(max_workers=6) as pool:
        probes=list(pool.map(trial,compatible))
    before={r["suite"] for r in probes if r["same_command"]==[True,True,False]}
    after={r["suite"] for r in probes if r["shared_command"]==[True,True,False]}
    for row in rows:
        if row["task"]!="mlreport":
            row["common_fields_raw_old_witness"]=None
            row["common_fields_shared_old_witness"]=None
            row["combined_original_new_projected_old"]=None
        else:
            row["common_fields_raw_old_witness"]=row["accepted"] and row["suite"] in before
            row["common_fields_shared_old_witness"]=row["accepted"] and row["suite"] in after
            new_cases={i for i,(reference,old,new) in enumerate(numeric(source[row["suite"]]),1)
                       if reference and not old and new}
            retained_cases={r["case"] for r in probes if r["suite"]==row["suite"]
                            and r["shared_command"]==[True,True,False]}
            row["combined_original_new_projected_old"]=row["accepted"] and any(
                first!=second for first in new_cases for second in retained_cases)
    with (ROOT/"三项目历史生成验收复评分-12-07.csv").open("w") as handle:
        out=csv.DictWriter(handle,fieldnames=rows[0],lineterminator="\n")
        out.writeheader()
        out.writerows(rows)
    (ROOT/"mlreport共用字段投影实测-12-07.json").write_text(
        json.dumps({"schema":schema,"observations":probes},indent=2)+"\n")
    for task in ("JobForge","MiniCC","mlreport"):
        group=[r for r in rows if r["task"]==task]
        print(task,len(group),[sum(bool(r[key]) for r in group) for key in
               ("accepted","rejects_both","new_witness","old_witness","both_witnesses",
                "common_fields_raw_old_witness","common_fields_shared_old_witness")],flush=True)
    print("common field probes",len(probes),*[sum(r[k]==[True,True,False] for r in probes)
                for k in ("same_command","shared_command")])


if __name__=="__main__":
    main()
