"""Replay changed upstream test modules on both sides of each merge."""
import io
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tarfile
import tempfile

repo, dependencies = map(Path, sys.argv[1:3])
anchor = "a7c783059e9bfaf89cc10583c205762fb44c6bf2"

def git(*args):
    return subprocess.check_output(["git", "-C", repo, *args])

for commit in git("log", anchor, "--first-parent", "--merges", "-10", "--format=%h").decode().splitlines():
    files = git("diff", "--name-only", commit + "^1", commit, "--", "tests/test*.py").decode().splitlines()
    if not files:
        print(commit, "no changed test module")
        continue
    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory)
        for version, revision in [("after", commit), ("before", commit + "^1")]:
            product = root / version
            data = git("archive", revision)
            with tarfile.open(fileobj=io.BytesIO(data)) as archive:
                archive.extractall(product, filter="data")
            case = root / "case"
            if not case.exists():
                shutil.copytree(product / "tests", case / "tests")
            env = dict(os.environ, PYTHONPATH=os.pathsep.join(map(str, [product, dependencies])), PYTEST_DISABLE_PLUGIN_AUTOLOAD="1")
            result = subprocess.run([sys.executable, "-m", "pytest", "-q", "-c", "/dev/null", "--tb=line", *files], cwd=case, env=env, capture_output=True, text=True, timeout=120)
            print(commit, version, result.returncode, result.stdout.strip().splitlines()[-1], flush=True)
            for line in result.stdout.splitlines():
                if line.startswith(("FAILED ", "ERROR ")):
                    print(" ", line[:220])
