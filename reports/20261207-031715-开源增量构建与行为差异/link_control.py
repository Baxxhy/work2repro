"""Disentangle chibicc object contents from linker input order."""
import argparse
import csv
import json
from pathlib import Path
import re

from build_compare import HERE, artifact, sandbox

cli=argparse.ArgumentParser(description=__doc__)
cli.add_argument("builds",type=Path)
args=cli.parse_args()
table=list(csv.DictReader((HERE/"逐提交构建结果-12-07.csv").open()))
controls=[]
for row in table:
    if row["project"]!="chibicc" or row["incremental_artifact"]==row["clean_artifact"]:
        continue
    root=args.builds/"chibicc"/row["commit"][:12]
    observations={}
    for mode in ("incremental","clean"):
        directory=root/mode
        objects=sorted(path.name for path in directory.glob("*.o"))
        build=sandbox(directory,["gcc","-std=c11","-g","-fno-common","-Wall","-Wno-switch",
                                 "-o","relinked",*objects])
        assert build.returncode==0, build.stderr
        observations[mode]={"objects":objects,"artifact":artifact(directory,"relinked")}
    order={mode:re.findall(r"\b\w+\.o\b",row[f"{mode}_compile"].split(" | ")[-1])
           for mode in observations}
    controls.append({"commit":row["commit"],"original_link_order":order,"sorted":observations,
                     "same_after_relink":observations["incremental"]==observations["clean"]})
(HERE/"链接顺序与规范重链接-12-07.json").write_text(json.dumps(controls,indent=2)+"\n")
print(len(controls),sum(row["same_after_relink"] for row in controls))
