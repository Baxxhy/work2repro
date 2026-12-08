"""Import completed repairs once the original replay exits, then validate the report."""
from pathlib import Path
import subprocess
import sys
import time

job = Path.cwd()
def active():
    path = Path("/proc") / (job/"pid").read_text().strip() / "stat"
    try:
        return path.read_text().rsplit(")",1)[1].split()[0] != "Z"
    except FileNotFoundError:
        return False
def wait():
    while active():
        time.sleep(45)

wait()
subprocess.run([sys.executable,"merge_generation_retry.py"],check=True)
wait()
subprocess.run([sys.executable,"summarize.py",sys.argv[1],"."],check=True)
with (job/"paired-final.json").open("w") as out:
    subprocess.run([sys.executable,"paired_final.py",sys.argv[1],"."],stdout=out,check=True)
