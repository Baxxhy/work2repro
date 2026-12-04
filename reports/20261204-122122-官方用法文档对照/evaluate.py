"""Replay unedited model suites against isolated pytest packages."""
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import _pytest
import pytest

assert pytest.__version__ == "9.2.0"
folder = Path(__file__).resolve().parent
edits = {
    "alias": ("config/__init__.py", 'x[0].origin == "override", x[1]', 'x[0].origin == "override", not x[1]'),
    "marker": ("mark/__init__.py", "if not strict_markers:", "if True:"),
}
results = []
is_control = "--control" in sys.argv
samples = [folder/"control-marker.json"] if is_control else (sorted(folder.glob("live-u*-excerpt.json")) if "--excerpt" in sys.argv else sorted([*folder.glob("live-u*-plain.json"),*folder.glob("live-u*-docs.json")]))
for sample in samples:
    feature = "marker" if is_control or sample.stem.split("-")[1] in ("u17","u43") else "alias"
    source = json.loads(sample.read_text())["source"]
    modes = ["reference","wrong","other_wording","reject_registered"] if feature=="marker" else ["reference","wrong"]
    for mode in modes:
        with tempfile.TemporaryDirectory() as temp:
            base = Path(temp)
            lib = base / "lib"
            for package in [_pytest, pytest]:
                shutil.copytree(Path(package.__file__).parent, lib / package.__name__,
                                ignore=shutil.ignore_patterns("__pycache__"))
            path, before, after = edits[feature]
            if mode=="other_wording":
                before, after = "Unknown marker(s) in '-m' expression", "Unregistered selection name(s)"
            if mode=="reject_registered":
                before, after = "expr.idents() - registered_markers", "expr.idents()"
            target = lib / "_pytest" / path
            assert target.read_text().count(before) == 1
            if mode != "reference":
                target.write_text(target.read_text().replace(before, after))
            (base / "test_generated.py").write_text(source)
            env = {**os.environ, "PYTHONPATH": str(lib), "PYTEST_DISABLE_PLUGIN_AUTOLOAD": "1", "PYTEST_ADDOPTS": ""}
            # Avoid loading plugins twice if generated source also requests pytester.
            cmd = [sys.executable, "-m", "pytest", "-p", "pytester", "-q", "test_generated.py"]
            try:
                proc = subprocess.run(cmd, cwd=base, env=env, capture_output=True, text=True, timeout=90)
                rc, out = proc.returncode, proc.stdout + proc.stderr
            except subprocess.TimeoutExpired:
                rc, out = 124, "timeout"
            results.append(dict(sample=sample.stem, mode=mode, rc=rc, output=out.replace(temp,"<temp>")))
            print(sample.stem, mode, rc, flush=True)
assert len(results)==(4 if is_control else 8 if "--excerpt" in sys.argv else 24)
if is_control:
    assert [r["rc"] for r in results] == [0,1,0,1]
(folder/("controls.json" if is_control else "excerpt-execution.json" if "--excerpt" in sys.argv else "execution.json")).write_text(json.dumps(results,indent=2))
