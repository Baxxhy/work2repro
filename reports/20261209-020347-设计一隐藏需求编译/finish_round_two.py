"""Validate the second round and allow a targeted artifact recovery pass."""
import json
from pathlib import Path
import subprocess
import sys
import time

job = Path.cwd()
def active(pid_file):
    try:
        p = Path("/proc") / pid_file.read_text().strip() / "stat"
        return p.read_text().rsplit(")", 1)[1].split()[0] != "Z"
    except FileNotFoundError:
        return False

decision_file = job/"decision.json"
while not decision_file.exists() or active(job/"decision.pid"):
    if not active(job/"decision.pid"):
        raise RuntimeError("Second-round decision ended without an artifact")
    time.sleep(30)
decision = json.loads(decision_file.read_text())
if not decision["start_round_two"]:
    raise SystemExit(0)

def wait_for_run():
    while active(job/"pid"):
        time.sleep(45)
    run, = (job/"output/runs").iterdir()
    stages = json.loads((run/"pipeline_stats.json").read_text())["stages_run"]
    assert {2,3,4,5} <= set(stages)

wait_for_run()
missing = json.loads(subprocess.check_output([sys.executable,"retry_failed_generation.py"],text=True))
if missing["retry"]:
    subprocess.run([sys.executable,"retry_failed_generation.py","--apply"],check=True)
    wait_for_run()
subprocess.run([sys.executable,"summarize.py",sys.argv[1],"."],check=True)
with (job/"paired-final.json").open("w") as out:
    subprocess.run([sys.executable,"paired_final.py",sys.argv[1],"."],stdout=out,check=True)
