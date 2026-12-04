"""Prepare private, portable pytest installations for tool-enabled runs."""
from pathlib import Path
import tempfile
import shutil
import tarfile
import sys
import importlib.util
import importlib.metadata as md
import json
here = Path(__file__).resolve().parent
prev = next(here.parent.glob("20261204-121041-*"))
targets={"u17":("marker","reference"),"u28":("alias","wrong"),"u43":("marker","wrong"),"u64":("alias","reference")}
with tempfile.TemporaryDirectory() as t:
    base=Path(t)
    lib=base/"vendor"
    lib.mkdir()
    for name in ["pytest","_pytest","iniconfig","packaging","pluggy","pygments","py"]:
        spec=importlib.util.find_spec(name)
        path=Path(spec.origin)
        if spec.submodule_search_locations:
            shutil.copytree(path.parent,lib/name,ignore=shutil.ignore_patterns("__pycache__"))
        else:
            shutil.copy2(path,lib/path.name)
    for name in ["pytest","iniconfig","packaging","pluggy","pygments"]:
        d=md.distribution(name)
        shutil.copytree(d._path,lib/d._path.name)
    for k,(feature,mode) in targets.items():
        p=base/k
        p.mkdir()
        shutil.copytree(lib,p/"lib")
        files={"marker":("mark/__init__.py","if not strict_markers:","if True:"),"alias":("config/__init__.py",'x[0].origin == "override", x[1]','x[0].origin == "override", not x[1]')}
        if mode=="wrong":
            path,a,b=files[feature]; f=p/"lib/_pytest"/path
            assert f.read_text().count(a)==1
            f.write_text(f.read_text().replace(a,b))
        (p/"work").mkdir()
        (p/"work/test_generated.py").write_text(json.loads((prev/f"{feature}-plain-1.json").read_text())["source"])
    with tarfile.open(sys.argv[1],"w:gz") as archive:
        for k in targets: archive.add(base/k,arcname=k)
