"""Drive one isolated Ninja build and capture whether a real interruption occurred."""
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import time


def main(kind):
    root = Path("/case")
    (root / "input.txt").write_text("keep this artifact\n")
    (root / "worker.py").write_text(
        "from pathlib import Path\n"
        "import sys, time\n"
        "Path('started').write_text('yes')\n"
        "time.sleep(float(sys.argv[1]))\n"
        "Path('built.txt').write_text(Path('input.txt').read_text())\n")
    pause = 2 if kind.startswith("interrupt") else 0.01
    plan = f"rule generate\n  command = /usr/bin/python3 worker.py {pause}\nbuild built.txt: generate input.txt\n"
    (root / "build.ninja").write_text(plan)
    args = ["/ninja", "built.txt"]
    if kind == "dry_run":
        args.insert(1, "-n")
    run = subprocess.Popen(args, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, start_new_session=True)
    signum = None
    if kind.startswith("interrupt"):
        signum = signal.SIGINT if kind == "interrupt_int" else signal.SIGTERM
        deadline = time.monotonic() + 1.2
        while time.monotonic() < deadline and not (root / "started").exists() and run.poll() is None:
            time.sleep(0.005)
        if not (root / "started").exists() or run.poll() is not None:
            signum = None
        else:
            os.kill(run.pid, signum)
    try:
        stdout, stderr = run.communicate(timeout=5)
    except subprocess.TimeoutExpired:
        os.killpg(run.pid, signal.SIGKILL)
        run.communicate()
        print(json.dumps({"timed_out": True}))
        return
    output = root / "built.txt"
    record = {"started": (root / "started").is_file(), "signal_sent": int(signum) if signum else None,
              "exit": run.returncode, "artifact": output.read_text() if output.is_file() else None,
              "interrupt_message": "interrupted by user" in stdout + stderr, "timed_out": False}
    print(json.dumps(record))


if __name__ == "__main__":
    main(sys.argv[1])
