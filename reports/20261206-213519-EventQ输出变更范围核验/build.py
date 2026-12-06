"""Stage and build only the public EventQ reference for rounds 9 and 10."""
import argparse
import hashlib
import shutil
import subprocess
from pathlib import Path

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("sources", type=Path)
parser.add_argument("go", type=Path)
parser.add_argument("workspace", type=Path)
args = parser.parse_args()
root = args.workspace.resolve()
root.mkdir()
home = root / "home"
home.mkdir()
app = root / "app"
app.mkdir()

env = {
    "PATH": "/usr/bin:/bin", "HOME": str(home), "LC_ALL": "C",
    "GOCACHE": str(root / "cache"), "GOTOOLCHAIN": "local", "GOPROXY": "off",
    "GOSUMDB": "off", "GOFLAGS": "-buildvcs=false",
}
for round_number in range(1, 11):
    solve = (args.sources / f"r{round_number}.sh").read_text()
    solve = solve.replace("/usr/local/go/bin/go", str(args.go.resolve())).replace("/app", str(app))
    # Upstream fallback solution lookup is unnecessary when preceding rounds are built in order.
    solve = solve.replace('"/tasks/', f'"{root}/unmounted/tasks/')
    solve = solve.replace('"/task/', f'"{root}/unmounted/task/')
    solve = solve.replace('"/work/', f'"{root}/unmounted/work/')
    solve = solve.replace('"/mnt/task/', f'"{root}/unmounted/mnt/task/')
    subprocess.run(["/bin/bash", "--noprofile", "--norc"],
                   input=solve, env=env, cwd=app, text=True, check=True, timeout=90)
    binary = app / "eventq"
    assert binary.is_file()
    if round_number in (9, 10):
        shutil.copy2(binary, root / f"round{round_number}")
        with binary.open("rb") as stream:
            print(round_number, hashlib.file_digest(stream, "sha256").hexdigest(), flush=True)
