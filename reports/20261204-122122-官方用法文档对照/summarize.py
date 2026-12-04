"""Export end-to-end outcomes without conflating file listing with reading."""
from pathlib import Path
import csv
import json

here=Path(__file__).resolve().parent
modes={}
for r in json.loads((here/"execution.json").read_text()):
    modes.setdefault(r["sample"],{})[r["mode"]]=r["rc"]
with (here/"逐份运行-12-04.csv").open("w") as f:
    w=csv.writer(f,lineterminator="\n")
    w.writerow(["样本","正确版","违例版","替代措辞","错误拒绝已登记","主指标成功","执行的命令数","保存的修改操作数"])
    for name,rs in sorted(modes.items()):
        actions=json.loads((here/(name+".json")).read_text())["actions"]
        w.writerow([name,rs["reference"],rs["wrong"],rs.get("other_wording"),rs.get("reject_registered"),int(rs["reference"]==0 and rs["wrong"]==1),sum(a["type"]=="command_execution" for a in actions),sum(a["type"]=="file_change" for a in actions)])
