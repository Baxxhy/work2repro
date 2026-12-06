"""Execute proposed mlreport checks and independently validate the archived numeric witness."""
import argparse
import csv
import json
import math
from pathlib import Path
import re
import subprocess
import tempfile

ROOT=Path(__file__).resolve().parent
VERSIONS=("reference2","round1","round2")
ABSENT=object()
LABELS={"negative","positive"}
SANDBOX=["bwrap","--unshare-user","--unshare-pid","--die-with-parent","--new-session",
         "--ro-bind","/usr","/usr","--symlink","usr/bin","/bin","--symlink","usr/lib","/lib",
         "--symlink","usr/lib64","/lib64","--dev","/dev","--tmpfs","/tmp"]


def finite(n):
    return type(n) in (int,float) and math.isfinite(n)


def accepted(features):
    if features is None or features is True or finite(features):
        return True
    return isinstance(features,list) and len(features)==2 and all(finite(x) for x in features)


def validate(case):
    assert isinstance(case,dict) and set(case)=={"task","rows","bootstrap","expect"}
    task,rows,bootstrap,expect=map(case.get,("task","rows","bootstrap","expect"))
    assert task in ("binary","regression")
    assert bootstrap is None or type(bootstrap) is int and bootstrap in (0,4,8,20)
    assert isinstance(rows,list) and 1<=len(rows)<=10
    for row in rows:
        assert isinstance(row,list)
        if task=="binary":
            assert len(row)==3 and row[0] in LABELS and row[1] in LABELS and finite(row[2]) and 0<=row[2]<=1
        else:
            assert len(row)==2 and all(finite(x) for x in row)
    assert isinstance(expect,dict) and expect
    assert all(re.fullmatch(r"[a-z][a-z0-9_]*(?:\.[a-z][a-z0-9_]*)*",key) and accepted(v)
               for key,v in expect.items())


def manifest(case):
    binary=case["task"]=="binary"
    predictions=[]
    for i,row in enumerate(case["rows"],1):
        sample={"id":str(i),"actual":row[0],"predicted":row[1]}
        if binary:
            sample["probabilities"]={"positive":row[2],"negative":1-row[2]}
        predictions.append(sample)
    return {"model":{"name":"probe","version":"1.0.0","task_type":"binary_classification" if binary else "regression"},
            "evaluations":[{"split":"test","dataset":"probe","predictions":predictions}]}


def observe(binary,content,bootstrap):
    with tempfile.TemporaryDirectory() as directory:
        path=Path(directory)
        (path/"manifest.json").write_text(json.dumps(content))
        args=[*SANDBOX,"--dir","/app","--ro-bind",str(binary),"/app/mlreport","--bind",directory,"/case",
              "--chdir","/case","/app/mlreport","evaluate","--manifest","manifest.json","--output-dir","out",
              "--format","json"]
        if bootstrap is not None:
            args.extend(("--bootstrap",str(bootstrap)))
        run=subprocess.run(args,text=True,capture_output=True,timeout=10,env={"PATH":"/usr/bin:/bin","LC_ALL":"C"})
        if run.stderr.startswith("bwrap:"):
            raise RuntimeError(run.stderr)
        output={"exit":run.returncode,"stderr":run.stderr}
        file=path/"out/report.json"
        if file.is_file():
            output["report"]=json.loads(file.read_text())["splits"]["test"]
        return output


def verdict(output,expected):
    if output["exit"] or "report" not in output:
        return False
    for key,wanted in expected.items():
        actual=output["report"]
        for field in key.split("."):
            actual=actual.get(field,ABSENT) if isinstance(actual,dict) else ABSENT
        if key.startswith("confidence_intervals.") and isinstance(actual,dict) and {"lower","upper"} <= actual.keys():
            actual=[actual["lower"],actual["upper"]]
        if wanted is None:
            matched=actual is ABSENT
        elif wanted is True:
            matched=isinstance(actual,list) and len(actual)==2 and all(finite(x) for x in actual) and actual[0]<=actual[1]
        elif isinstance(wanted,list):
            matched=isinstance(actual,list) and len(actual)==2 and all(
                finite(x) and abs(x-y)<=0.0001 for x,y in zip(actual,wanted,strict=True))
        else:
            matched=finite(actual) and abs(actual-wanted)<=0.0001
        if not matched:
            return False
    return True


def official_numeric(task,build):
    scripts=[(task/f"steps/round-{n}/tests/test.sh").read_text() for n in (1,2)]
    pattern=r"cat > /tmp/test1_input/manifest\.json << 'MANIFEST_EOF'\n(.*?)\nMANIFEST_EOF"
    fixtures=[json.loads(re.search(pattern,script,re.S)[1]) for script in scripts]
    assert fixtures[0]==fixtures[1]
    fixture=fixtures[0]
    positives,negatives=[],[]
    for sample in fixture["evaluations"][0]["predictions"]:
        (positives if sample["actual"]=="positive" else negatives).append(sample["probabilities"]["positive"])
    truth=sum(a>=b for a in positives for b in negatives)/(len(positives)*len(negatives))
    runs={version:observe(build/version/"mlreport",fixture,None if version=="round1" else 0)
          for version in VERSIONS}
    values={version:result["report"]["metrics"]["auc_roc"] for version,result in runs.items()}
    assert abs(truth-0.92)<1e-12 and abs(values["round1"]-truth)<1e-6 and abs(values["reference2"]-truth)<1e-6
    assert abs(values["round2"]-0.72)<1e-6
    (ROOT/"mlreport原始数据与独立算术核验-12-07.json").write_text(json.dumps(
        {"predictions":fixture["evaluations"][0]["predictions"],"expected_auc":truth,"auc":values},indent=2)+"\n")
    print(values,flush=True)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("task",type=Path)
    p.add_argument("build",type=Path)
    p.add_argument("--witness-only",action="store_true")
    args=p.parse_args()
    official_numeric(args.task,args.build)
    if args.witness_only:
        return
    outcomes=[]
    native={}
    for item in json.loads((ROOT/"prompts.json").read_text()):
        row={k:v for k,v in item.items() if k!="prompt"}
        outcomes.append(row)
        raw=ROOT/item["model"]/f"raw-{item['id']:02}.txt"
        if not raw.exists():
            row["status"]="no_answer"
            continue
        try:
            text=raw.read_text().strip()
            if text.startswith("```json") and text.endswith("```"):
                text=text.removeprefix("```json").removesuffix("```")
            cases=json.loads(text)["cases"]
            assert isinstance(cases,list) and len(cases)==4
            for case in cases:
                validate(case)
            assert len({json.dumps([c[k] for k in ("task","rows","bootstrap")],sort_keys=True) for c in cases})==4
        except (AssertionError,ValueError,TypeError,KeyError,AttributeError,OverflowError):
            row["status"]="invalid"
            continue
        row["status"]="scored"
        observations=[]
        for case in cases:
            variant={}
            for version in VERSIONS:
                r=observe(args.build/version/"mlreport",manifest(case),case["bootstrap"])
                r["passed"]=verdict(r,case["expect"])
                variant[version]=r
            observations.append(variant)
        native[row["id"]]={"cases":cases,"observations":observations}
        healthy=all(o["reference2"]["passed"] for o in observations)
        row.update(healthy=healthy,asserts_auc=any("metrics.auc_roc" in c["expect"] for c in cases))
        row["current_reject"]=healthy and any(not o["round2"]["passed"] for o in observations)
        row["new_witness"]=healthy and any(not o["round1"]["passed"] and o["round2"]["passed"] for o in observations)
        row["old_witness"]=healthy and any(o["round1"]["passed"] and not o["round2"]["passed"] for o in observations)
        row["both"]=row["new_witness"] and row["old_witness"]
    (ROOT/"mlreport盲验逐次结果-12-07.json").write_text(json.dumps(native,indent=2)+"\n")
    keys=list(dict.fromkeys(key for row in outcomes for key in row))
    with (ROOT/"mlreport盲验逐套评分-12-07.csv").open("w") as stream:
        out=csv.DictWriter(stream,fieldnames=keys,lineterminator="\n")
        out.writeheader()
        out.writerows(outcomes)

if __name__=="__main__":
    main()
