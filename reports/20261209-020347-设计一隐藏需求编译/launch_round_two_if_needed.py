"""Allow one revised full run after a complete first round misses its targets."""
from pathlib import Path
import json
import subprocess
import sys
import time

first, second = map(Path,sys.argv[1:])
report = first/"paired-final.json"
while not report.is_file() or not report.stat().st_size:
    watcher = Path("/proc")/(first/"finish_round_one.pid").read_text().strip()/"stat"
    if not watcher.exists() or watcher.read_text().rsplit(")",1)[1].split()[0]=="Z":
        raise RuntimeError("First-round report supervisor exited early")
    time.sleep(45)
# The producer may still be writing the JSON when it first appears.
for attempt in range(4):
    try:
        paired = json.loads(report.read_bytes())
        break
    except json.JSONDecodeError:
        if attempt == 3:
            raise
        time.sleep(5)
summary = json.loads((first/"design1-comparison.json").read_bytes())
assert paired["total"] == summary["lite"] == summary["compiled"] == summary["generation_success"] == 100
m = {k:v["trial"] for k,v in paired["metrics"].items()}
passed = m["sound"] >= 46 and m["gold_firings"] < 10 and m["cross_firings"] < 14 and m["detected"] >= 53
decision = {"first_round":m, "met_targets":passed, "start_round_two":not passed}
(second/"decision.json").write_text(json.dumps(decision,indent=2))
if not passed:
    with (second/"run.log").open("ab") as out:
        process=subprocess.Popen(["bash","launch.sh","--tag","design1-revised-lite100","--n-concurrent","12","--stages","1","2","3","4","5"],
                                 cwd=second,stdout=out,stderr=out,stdin=subprocess.DEVNULL,start_new_session=True)
    (second/"pid").write_text(str(process.pid))
    print(f"Round 2 started with PID {process.pid}",flush=True)
else:
    print("First round met all four targets",flush=True)
