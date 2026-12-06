"""Verify candidate transitions against logged input and oracle fields without exporting raw logs."""
from argparse import ArgumentParser
from collections import Counter, defaultdict
import csv
import hashlib
import json
from pathlib import Path
import re
import subprocess
import tarfile

from screen import CASE, ROOT

DETAIL = re.compile(r'input="(.*?)" expected="(.*?)" actual="(.*?)" failure_reason="(.*)"$')
NOT_DISCLOSED = {"", "n/a", "none", "na", "not captured", "-", "?"}


def digest(value):
    return hashlib.sha256(value.encode()).hexdigest()


def main():
    cli=ArgumentParser(description=__doc__)
    cli.add_argument("archives",type=Path,nargs="+")
    cli.add_argument("--local-evidence",type=Path)
    options=cli.parse_args()
    groups=json.loads((ROOT/"严格候选与规则追溯线索-12-07.json").read_text())
    cases=[]
    wanted=defaultdict(set)
    for bucket in ("strict","base_to_check"):
        for row in groups[bucket]:
            after=row["verifier_path"]
            before=re.sub(r"/steps/round-\d+/verifier/",f"/steps/round-{row['round']-1}/verifier/",after)
            for source_round,ref,scenario in row["witness_keys"]:
                identifier=(source_round,ref,scenario)
                cases.append((bucket,row,before,after,identifier))
                wanted[before].add(identifier)
                wanted[after].add(identifier)
    matches={}
    for archive in options.archives:
        with subprocess.Popen(["zstd","-dc",str(archive)],stdout=subprocess.PIPE) as child:
            with tarfile.open(fileobj=child.stdout,mode="r|") as stream:
                for member in stream:
                    if member.name not in wanted or not member.isfile():
                        continue
                    text=stream.extractfile(member).read().decode(errors="replace")
                    for line in text.splitlines():
                        found=CASE.match(line)
                        if not found:
                            continue
                        cid,origin,ref,kind,status,intent,scenario=found.groups()
                        if origin!="base" and not re.fullmatch(r"round-\d+",origin):
                            continue
                        identifier=(0 if origin=="base" else int(origin.split("-")[1]),ref,scenario)
                        if identifier not in wanted[member.name]:
                            continue
                        details=DETAIL.search(line,found.end()-len("input="))
                        matches[(member.name,identifier)]=(status,intent,details.groups() if details else None)
            child.stdout.read()
            assert child.wait()==0
    evidence=[]
    summary=Counter()
    local=[]
    for bucket,row,before,after,key in cases:
        a=matches.get((before,key))
        b=matches.get((after,key))
        assert a and b and a[0]=="success" and b[0]=="fail", (before,key)
        values={"bucket":bucket,"task":row["task"],"model":row["model"],"trial":row["trial"],
                "round":row["round"],"origin":key[0],"requirement":key[1],"scenario":key[2],
                "same_intent":a[1]==b[1],"details_available":bool(a[2] and b[2])}
        if a[2] and b[2]:
            x,y=a[2],b[2]
            values.update(same_input=x[0]==y[0], disclosed_input=all(z[0].strip().lower() not in NOT_DISCLOSED for z in (x,y)),
                          same_expected=x[1]==y[1], disclosed_expected=all(z[1].strip().lower() not in NOT_DISCLOSED for z in (x,y)),
                          before_input_sha256=digest(x[0]),after_input_sha256=digest(y[0]),
                          before_expected_sha256=digest(x[1]),after_expected_sha256=digest(y[1]))
            local.append({**values,"input":y[0],"expected":y[1],"actual":y[2],"reason":y[3],
                          "before_input":x[0],"before_expected":x[1]})
        evidence.append(values)
        for metric in ("details_available","same_intent","same_input","same_expected","disclosed_input",
                       "disclosed_expected"):
            summary[metric] += bool(values.get(metric))
    fields=list(dict.fromkeys(k for row in evidence for k in row))
    with (ROOT/"原始日志的见证字段复核-12-07.csv").open("w") as handle:
        out=csv.DictWriter(handle,fieldnames=fields,lineterminator="\n")
        out.writeheader()
        out.writerows(evidence)
    if options.local_evidence:
        options.local_evidence.write_text(json.dumps(local,ensure_ascii=False,indent=2)+"\n")
    print(len(evidence),dict(summary))


if __name__=="__main__":
    main()
