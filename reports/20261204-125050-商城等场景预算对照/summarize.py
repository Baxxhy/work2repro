from pathlib import Path
import csv,json
p=Path(__file__).resolve().parent
raw=json.loads((p/"execution.json").read_text())
def rows(cond,suite,mode):
    return [r for r in raw if (r["cond"],r["suite"],r["mode"])==(cond,suite,mode)]
summary=[]
for cond in ("single","stack"):
    variants=["strict","always"]+(["gross"] if cond=="stack" else [])
    for i in range(4):
        ref=rows(cond,i,"reference")
        passed=all(r["passed"] for r in ref)
        results={}
        for m in variants:
            wrong=rows(cond,i,m)
            reaches=any(r["actual_cents"]!=w["actual_cents"] for r,w in zip(ref,wrong))
            killed=passed and any(not w["passed"] for w in wrong)
            results[m]=(reaches,killed)
        if i==0:
            assert passed and all(v==(True,True) for v in results.values())
            continue
        row={"condition":cond,"suite":i,"valid_rows":sum(r["passed"] for r in ref),"valid_suite":int(passed)}
        for m in ("strict","always","gross"):
            for index,k in enumerate(["distinguished","effective_kill"]):
                row[m+"_"+k]=int(results[m][index]) if m in results else None
        summary.append(row)
        print(row)
with (p/"逐套结果-12-04.csv").open("w") as f:
    w=csv.DictWriter(f,fieldnames=list(summary[0]),lineterminator="\n")
    w.writeheader();w.writerows(summary)
