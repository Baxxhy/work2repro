from pathlib import Path
import csv
import re
import sys
import tarfile
root=Path(__file__).resolve().parent
with tarfile.open(sys.argv[1]) as tar:
    files=sorted(m.name for m in tar.getmembers() if m.isfile() and "/features/shop/" in m.name and m.name.endswith(".feature"))
    rows=[]
    for i in range(20):
        pos=(2*i+1)*len(files)//40
        name=files[pos]
        text=tar.extractfile(name).read().decode("utf-8-sig")
        heads=list(re.finditer(r"^\s*(?:Scenario(?: Outline)?):\s*(.+)$",text,re.M))
        assert heads,name
        prefix=text[:heads[0].start()]
        scenario=text[heads[0].end():heads[1].start() if len(heads)>1 else len(text)]
        background=prefix.split("Background:",1)[-1] if "Background:" in prefix else ""
        feature=re.search(r"Feature:\s*(.*)",prefix)[1]
        explicit=any(re.match(r"\s*Given\s+",line) for line in (background+"\n"+scenario).splitlines())
        path=name.split("/",1)[1]
        rows.append([i+1,pos+1,path,feature,heads[0][1],int(explicit)])
        print(i+1,path,"\n",prefix.strip(),"\n",heads[0][1],scenario.strip())
with (root/"取样索引-12-04.csv").open("w") as f:
    w=csv.writer(f,lineterminator="\n");w.writerow(["序号","文件位置","路径","功能","场景","显式Given"]);w.writerows(rows)
