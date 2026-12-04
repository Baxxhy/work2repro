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
for sample in sorted([*folder.glob("alias-*.json"), *folder.glob("marker-*.json")]):
    feature = sample.name.split("-")[0]
    source = json.loads(sample.read_text())["source"]
    for mode in ["reference", "wrong"]:
        with tempfile.TemporaryDirectory() as temp:
            base = Path(temp)
            lib = base / "lib"
            for package in [_pytest, pytest]:
                shutil.copytree(Path(package.__file__).parent, lib / package.__name__,
                                ignore=shutil.ignore_patterns("__pycache__"))
            path, before, after = edits[feature]
            target = lib / "_pytest" / path
            assert target.read_text().count(before) == 1
            if mode == "wrong":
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
assert len(results)==16
(folder/"execution.json").write_text(json.dumps(results,indent=2))
