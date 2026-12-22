"""Export usage of the unscored development pass, independent from the final run."""
from pathlib import Path
import hashlib, json, csv
from collections import Counter
rows=[]
for root in sorted(Path(".").glob("trace-*/raw/*")):
    cost=Counter()
    calls=list(root.glob("*/request.json"))
    for path in calls:
        event=path.parent/"events.json"
        if event.exists():
            cost.update({k:v or 0 for k,v in json.loads(event.read_text())[-1]["usage"].items()})
    f=root/"final.py"
    if not f.exists():f=root/"error.txt"
    rows.append(dict(group=root.parent.parent.name,repo=root.name.split(".")[0],calls=len(calls),
                     usage_records=len(list(root.glob("*/events.json"))),input=cost["input_tokens"],output=cost["output_tokens"],
                     valid_file=f.suffix==".py",sha256=hashlib.sha256(f.read_bytes()).hexdigest()))
assert len(rows)==20
with open("preflight.csv","w") as f:
    writer=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
print("preflight", len(rows),sum(r["valid_file"] for r in rows), sum(r["input"]+r["output"] for r in rows))
