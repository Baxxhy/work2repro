from pathlib import Path
import json
import csv
here=Path(__file__).resolve().parent
previous=next(here.parent.glob("20261204-121041-*"))
def index(folder,filename):
    pairs={}
    for r in json.loads((folder/filename).read_text()):
        pairs.setdefault(r["sample"],{})[r["mode"]]=r["rc"]
    return pairs
initial=index(previous,"execution.json")
rows=[]
for sample,pair in index(here,"execution.json").items():
    origin,seen=sample.rsplit("-",1)
    src=json.loads((here/(sample+".json")).read_text())
    original=json.loads((previous/(origin+".json")).read_text())["source"]
    rows.append([origin,seen,initial[origin][seen],src["verdict"],original.strip()!=src["source"].strip(),pair["reference"],pair["wrong"],int(pair["reference"]==0 and pair["wrong"]==1)])
with (here/"逐项结果-12-04.csv").open("w") as f:
    w=csv.writer(f,lineterminator="\n");w.writerow(["原测试","反馈来自","初始可见退出码","模型归因","代码变化","正确版退出码","违例版退出码","双侧有效"]);w.writerows(rows)
for row in rows:print(*row)
