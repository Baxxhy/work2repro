"""Reproduce the official group summaries and pool their numerators and denominators."""
import csv, json, hashlib, math
from pathlib import Path

root=Path(__file__).resolve().parent
def data(name):
    return list(csv.DictReader((root/(name+".csv")).open()))

tasks=data("tasks")
assert len(tasks)==20 and len(data("arms"))==78
ids={tuple(line.split()) for line in (root/"lite10.tsv").read_text().splitlines()}
for g in ("trace-gold","trace-mutant","combined"):
    rows=[r for r in tasks if g=="combined" or r["group"]==g]
    total=[sum(int(t[k]) for t in rows) for k in ("faithful","detect","false_alarm")]
    edges=[float(t["edge"]) for t in rows if t["edge"]]
    avg=sum(edges)/len(edges)
    if g!="combined":
        assert len(rows)==10 and {(iid.split('.')[0],sid) for iid,sid in ids}=={(r["repo"],r["spec"]) for r in rows}
        summary=json.loads((root/(g+".json")).read_text())
        counts=summary["counts"]
        assert counts["certs"]==10 and counts["broken"]==1
        assert total==[counts["sound"],counts["detected"],summary["unsound_certs"]["counts"]["unsound"]]
        assert len(edges)==summary["edge_depth"]["n"] and math.isclose(avg,summary["edge_depth"]["mean"])
        manifest=root/(g+".submissions")
        assert hashlib.sha256(manifest.read_bytes()).hexdigest() in (root/"frozen.txt").read_text()
        assert all(r["sha256"] in manifest.read_text() for r in rows)
    print(g,"n",len(rows),"faithful, detected, false alarms",total,"edge",avg,"edge_n",len(edges))
print("Known tokens",sum(int(t["total_known_tokens"]) for t in data("launch-cost")))
