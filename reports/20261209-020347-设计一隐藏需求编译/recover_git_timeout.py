"""Resume this experiment after verified testbed Git indexing timeouts."""
from pathlib import Path
import os
import re
import signal
import subprocess
import time

old = int(Path("pid").read_text())
assert str(Path.cwd() / "run_hidden.py").encode() in Path(f"/proc/{old}/cmdline").read_bytes().split(b"\0")
runner = Path("run_hidden.py")
code = runner.read_text()
marker = "from eval_pipeline.run import main"
assert code.count(marker) == 1 and "_run_task_state_cmd" not in code
replacement = marker + '''

# Allow Git indexing to finish under shared disk contention.
from eval_pipeline import task_state
_original_run_cmd = task_state._run_cmd
def _run_task_state_cmd(container, command, timeout=60):
    if command == "cd /testbed && git add -A":
        timeout = max(timeout, 300)
    return _original_run_cmd(container, command, timeout=timeout)
task_state._run_cmd = _run_task_state_cmd
'''
fixed = code.replace(marker, replacement)
compile(fixed, str(runner), "exec")
runner.write_text(fixed)
run, = Path("output/runs").resolve().iterdir()
assert not (run / "pipeline_stats.json").exists()
os.kill(old, signal.SIGTERM)
time.sleep(1)
log = Path("run.log").read_text()
names = set(re.findall(r"(?:Container |Creating container: )(fb-eval-[\w.-]+)", log))
env = dict(os.environ, DOCKER_HOST="unix:///run/mutate-docker.sock")
try:
    active = set(subprocess.check_output(["docker", "ps", "--format", "{{.Names}}"],
                                       env=env, text=True, timeout=12).splitlines())
    if active & names:
        with open("recovery-cleanup.log", "ab") as cleanup:
            subprocess.Popen(["docker","stop","-t","1",*sorted(active & names)],env=env,
                             stdin=subprocess.DEVNULL, stdout=cleanup, stderr=cleanup, start_new_session=True)
finally:
    with open("run.log", "ab") as out:
        proc = subprocess.Popen(["bash","launch.sh","--resume",str(run),"--stages","2","3","4","5",
                                 "--skip-existing","--n-concurrent","12"],
                                stdout=out, stderr=out, stdin=subprocess.DEVNULL, start_new_session=True)
    Path("pid").write_text(str(proc.pid))
    print("Resumed PID",proc.pid)
