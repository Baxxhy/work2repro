"""Count each model request directory once across launches. Run inside release/."""
from pathlib import Path
import csv, json

def usage(task):
    calls=0
    tokens=0
    for p in task.glob("*/events.json"):
        u=json.loads(p.read_text())[-1]["usage"]
        calls+=1
        tokens+=u["input_tokens"]+u["output_tokens"]
    return calls,tokens,len(list(task.glob("*/error.txt")))

if __name__=="__main__":
    rows=[]
    for group in ("trace-gold","trace-mutant"):
        for iid,sid in [line.split() for line in Path("SpecTrace/lite10.tsv").read_text().splitlines()]:
            p=Path(group)/"raw"/(iid+"_"+sid)
            old=Path("..")/p
            mid=Path("../final")/p
            marker=mid/"restart.json"
            reused=marker.exists() and json.loads(marker.read_text())["reused"]
            if reused:
                assert (old/"final.py").read_bytes()==(mid/"final.py").read_bytes()
            first=usage(old)
            second=(0,0,0) if reused else usage(mid)
            def incremental(current,prior):
                resume=current/"resume.json"
                earlier=usage(prior) if resume.exists() and json.loads(resume.read_text())["reused"] else (0,0,0)
                return tuple(a-b for a,b in zip(usage(current),earlier))
            delivery=Path("../delivery")/p
            third=incremental(delivery,mid)
            fourth=incremental(p,delivery)
            rows.append((group,iid,sid,reused,*first,*second,*third,*fourth,first[1]+second[1]+third[1]+fourth[1]))
    with open("launch-cost.csv","w") as f:
        w=csv.writer(f,lineterminator="\n")
        w.writerow("group instance spec reused initial_calls initial_tokens initial_failed_attempts new_calls new_tokens new_failed_attempts finish_calls finish_tokens finish_failed_attempts observe_calls observe_tokens observe_failed_attempts total_known_tokens".split())
        w.writerows(rows)
    print("Known tokens including initial attempts",sum(r[-1] for r in rows))
