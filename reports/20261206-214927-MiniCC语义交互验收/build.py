"""Build the published MiniCC reference snapshots from their sequential solve scripts."""
import argparse
import os
from pathlib import Path
import shutil
import subprocess

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("task", type=Path)
parser.add_argument("workspace", type=Path)
args = parser.parse_args()
workspace = args.workspace.resolve()
workspace.mkdir()
app = workspace / "app"
shutil.copytree(args.task / "environment" / "app", app)
home = workspace / 'home'
home.mkdir()
env = {"PATH": os.environ["PATH"], "HOME": str(home), "LC_ALL": "C"}
for round_number in range(1, 9):
    script = (args.task / f"steps/round-{round_number}/solution/solve.sh").read_text()
    script = script.replace("/app", str(app))
    run = subprocess.run(["/bin/bash", "--noprofile", "--norc"], input=script,
                         cwd=app, env=env, capture_output=True, text=True, timeout=45)
    (workspace / f"build-{round_number}.log").write_text(run.stdout + run.stderr)
    if run.returncode:
        raise RuntimeError((round_number, run.stdout[-1200:], run.stderr[-1200:]))
    if round_number in (5, 8):
        shutil.copytree(app, workspace / f"round{round_number}")
    print(round_number, "build OK", flush=True)
