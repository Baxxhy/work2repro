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
def proof_files(root):
    run, = (root/"output/runs").iterdir()
    parent = run/"proof_results"
    return {f.relative_to(parent).as_posix() for f in parent.glob("*/*.json")}

baseline = Path(sys.argv[1])
expected = proof_files(baseline)
assert len(expected) == 414
observed = proof_files(job)
assert observed <= expected
missing_arms = expected - observed
if missing_arms:
    (job/"missing-replay-arms.json").write_text(json.dumps(sorted(missing_arms),indent=2))
    run, = (job/"output/runs").iterdir()
    with (job/"run.log").open("ab") as out:
        process = subprocess.Popen(["bash","launch.sh","--resume",str(run),"--stages","2","3","4","5",
                                    "--skip-existing","--n-concurrent","12"],stdout=out,stderr=out,
                                   stdin=subprocess.DEVNULL,start_new_session=True)
    (job/"pid").write_text(str(process.pid))
    print(f"Recovering {len(missing_arms)} missing replay arms; PID {process.pid}",flush=True)
    wait_for_run()
assert proof_files(job)==expected
subprocess.run([sys.executable,"summarize.py",sys.argv[1],"."],check=True)
with (job/"paired-final.json").open("w") as out:
    subprocess.run([sys.executable,"paired_final.py",sys.argv[1],"."],stdout=out,check=True)
