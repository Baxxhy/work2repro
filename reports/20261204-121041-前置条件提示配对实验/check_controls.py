"""Verify the perturbations against the prior six hand-written examples."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import _pytest

base = Path(__file__).resolve().parent
replay = next(base.parent.glob("20261204-120724-*/replay.py"))
with tempfile.TemporaryDirectory() as tmp:
    lib = Path(tmp)
    shutil.copytree(Path(_pytest.__file__).parent, lib/"_pytest",ignore=shutil.ignore_patterns("__pycache__"))
    for filename, old, new in [
        ("mark/__init__.py", "if not strict_markers:", "if True:"),
        ("config/__init__.py", 'x[0].origin == "override", x[1]', 'x[0].origin == "override", not x[1]'),
    ]:
        path=lib/"_pytest"/filename
        assert path.read_text().count(old)==1
        path.write_text(path.read_text().replace(old,new))
    r=subprocess.run([sys.executable,str(replay)],env={**os.environ,"PYTHONPATH":tmp},capture_output=True,text=True)
    rows=json.loads(r.stdout)
    assert [row["actual"] for row in rows]==[5,5,0,0,1,1]
    (base/"control.json").write_text(json.dumps(rows,indent=2))
