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
live_mode = "--live" in sys.argv
samples = list(folder.glob("live-u*.json")) if live_mode else [*folder.glob("alias-*.json"), *folder.glob("marker-*.json")]
diagnose = "--diagnose" in sys.argv
if diagnose:
    samples = [folder/"live-u17.json"]
    live_mode = True
for sample in sorted(samples):
    feature = ({"u17":"marker","u43":"marker","u28":"alias","u64":"alias"}[sample.stem.split("-")[1]] if live_mode else sample.name.split("-")[0])
    source = json.loads(sample.read_text())["source"]
    if diagnose:
        assert source.count("[pytest]") == 1
        source = source.replace("[pytest]", "[tool.pytest]")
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
assert len(results)==(2 if diagnose else 8 if live_mode else 32)
(folder/("diagnosis.json" if diagnose else "live-execution.json" if live_mode else "execution.json")).write_text(json.dumps(results,indent=2))
