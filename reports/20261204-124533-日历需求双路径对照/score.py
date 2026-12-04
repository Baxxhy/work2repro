import csv,json
from pathlib import Path
root=Path(__file__).resolve().parent
rows=json.loads((root/"generated.json").read_text())["runs"]
pairs={}
for r in rows:
    pairs.setdefault((r["feature"],r["sample"]),{})[r["mode"]]=r
with (root/"运行与检错-12-04.csv").open("w") as f:
    w=csv.writer(f,lineterminator="\n")
    w.writerow(["需求","生成","正确版退出码","违例","违例退出码","最终有效检错"])
    for (feature,sample),rs in pairs.items():
        ref=rs["reference"]["rc"]
        for mode,row in rs.items():
            if mode!="reference":
                w.writerow([feature,sample,ref,mode,row["rc"],int(ref==0 and row["rc"]==1)])
                print(feature,sample,ref,mode,row["rc"],row["output"].splitlines()[-1])
assert len(pairs)==6 and len(rows)==18
