"""Inventory MiniCC round-7 test witnesses and explicit terminal build commands."""
import argparse
import csv
import json
from pathlib import Path
import re
import subprocess
import tarfile

HERE = Path(__file__).resolve().parent
PATH = re.compile(r"/theme_d1_w2_code_build_brownfield_modification/harbor_jobs/"
                  r"([^/]+)/([^/]+)/([^/]+)/steps/round-([67])/(verifier/test-stdout\.txt|agent/trajectory\.json)$")
CHECK = re.compile(r'^CASE_RESULT .*?status=(\S+) intent="[^"]*" scenario="(todo_nested_calls|if_else)"', re.M)
SAFE_PREFIX = re.compile(r"^(?:cd /app && )?(make(?:\s+clean)?)(?=\s|$)")


def counts(data):
    modes = {"clean":0,"ordinary":0}
    for step in data.get("steps",[]):
        for call in step.get("tool_calls",[]):
            if call.get("function_name") != "bash_command":
                continue
            lines = call.get("arguments",{}).get("keystrokes","").splitlines()
            if not lines or lines[0].startswith("#"):
                continue
            # Match only explicit shell lines that start a make command. No commands are executed.
            match = SAFE_PREFIX.match(lines[0].strip())
            if match:
                modes["clean" if match[1] == "make clean" else "ordinary"] += 1
    return modes


def main():
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("archives",type=Path,nargs="+")
    args=cli.parse_args()
    unit={}
    for archive in args.archives:
        with subprocess.Popen(["zstd","-dc",str(archive)],stdout=subprocess.PIPE) as process:
            with tarfile.open(fileobj=process.stdout,mode="r|") as source:
                for member in source:
                    match = PATH.search(member.name)
                    if not match or not member.isfile():
                        continue
                    model,stamp,trial,stage,kind=match.groups()
                    row=unit.setdefault((model,stamp,trial),{"model": model,"stamp":stamp,"trial":trial})
                    content=source.extractfile(member).read()
                    if kind.startswith("verifier"):
                        cases=CHECK.findall(content.decode(errors="replace"))
                        row.update({f"round{stage}_{case}":status for status,case in cases})
                    elif kind.startswith("agent") and stage=="7":
                        metrics=counts(json.loads(content))
                        row.update({f"round7_make_{key}":value for key,value in metrics.items()})
            assert process.wait()==0
    rows=[row for _,row in sorted(unit.items())]
    fields=list(dict.fromkeys(key for row in rows for key in row))
    with (HERE/"MiniCC项目公开第七轮轨迹普查-12-07.csv").open("w") as stream:
        out=csv.DictWriter(stream,fieldnames=fields,lineterminator="\n")
        out.writeheader()
        out.writerows(rows)
    for case in ("todo_nested_calls","if_else"):
        matched=[r for r in rows if r.get(f"round6_{case}") and r.get(f"round7_{case}")]
        drop=[r["model"] for r in matched if r[f"round6_{case}"]=="success" and r[f"round7_{case}"]=="fail"]
        print(case,len(rows),len(matched),drop)


if __name__=="__main__":
    main()
