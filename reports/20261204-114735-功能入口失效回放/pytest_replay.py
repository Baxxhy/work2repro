"""Run real pytest and upstream tests against four isolated copies of its discovery code."""
import ast,json,os,shutil,subprocess,sys,tempfile,textwrap
import xml.etree.ElementTree as ET
from pathlib import Path
import _pytest,pytest
P=Path(__file__).resolve().parent
up=Path(sys.argv[1]).read_text()
names={"test_pytest_toml","test_empty_pytest_toml","test_pytest_toml_trumps_pytest_ini"}
functions={}
for node in ast.walk(ast.parse(up)):
    if isinstance(node,ast.FunctionDef) and node.name in names:
        first=min([d.lineno for d in node.decorator_list]+[node.lineno])
        functions[node.name]=textwrap.dedent("\n".join(up.splitlines()[first-1:node.end_lineno]))
assert set(functions)==names and pytest.__version__=="9.2.0"
sources={"upstream":"from __future__ import annotations\nimport pytest\n"+"class TestOriginal:\n"+textwrap.indent("\n\n".join(functions.values()),"    ")}
sources.update({f"luna{i}":json.loads((P/f"pytest-{i}.json").read_text())["source"] for i in (1,2)})
# Researcher-only checks: repair fixture identity independently of product changes.
sources["fixture-corrected"]=sources["luna1"].replace("pytester.makeini(","write_ini(pytester,").replace("addopts = ''","addopts = []").replace("addopts = '--definitely-invalid-option'","addopts = ['--definitely-invalid-option']")
sources["fixture-corrected"]="import textwrap\ndef write_ini(pytester, body):\n    (pytester.path / 'pytest.ini').write_text(textwrap.dedent(body).strip(),encoding='utf-8')\n"+sources["fixture-corrected"]
sources["explicit-upstream-fixture"]=sources["upstream"].replace("pytester.makeini(","write_ini(pytester,")
sources["explicit-upstream-fixture"]=sources["explicit-upstream-fixture"].replace("import pytest","import pytest\nimport textwrap\ndef write_ini(pytester,body):\n    (pytester.path/'pytest.ini').write_text(textwrap.dedent(body).strip(),encoding='utf-8')",1)
# Keep the helper call unchanged: repair only the invalid TOML value type.
sources["value-only"]=sources["luna1"].replace("addopts = ''","addopts = []").replace("addopts = '--definitely-invalid-option'","addopts = ['--definitely-invalid-option']")
results={}
with tempfile.TemporaryDirectory() as tmp:
    for mode in ("reference","visible-off","hidden-off","ini-first"):
        root=Path(tmp)/mode;root.mkdir()
        lib=root/"lib"
        for module in (_pytest,pytest):
            shutil.copytree(Path(module.__file__).parent,lib/module.__name__,ignore=shutil.ignore_patterns("__pycache__","*.pyc"))
        f=lib/"_pytest/config/findpaths.py";s=f.read_text()
        key="    config_names = list(CONFIG_LOADERS_BY_NAME)"
        assert s.count(key)==1
        extra={"reference":"","visible-off":"\n    config_names.remove('pytest.toml')","hidden-off":"\n    config_names.remove('.pytest.toml')","ini-first":"\n    config_names.remove('pytest.ini')\n    config_names.insert(0,'pytest.ini')"}[mode]
        s=s.replace(key,"    candidates = dict(CONFIG_LOADERS_BY_NAME)\n"+key+extra+"\n    candidates = {name: candidates[name] for name in config_names}")
        assert s.count("CONFIG_LOADERS_BY_NAME.items()")==1
        f.write_text(s.replace("CONFIG_LOADERS_BY_NAME.items()","candidates.items()"))
        results[mode]={}
        for group,source in sources.items():
            work=root/group;work.mkdir()
            (work/"test_case.py").write_text(source)
            env={**os.environ,"PYTHONPATH":str(lib),"PYTEST_DISABLE_PLUGIN_AUTOLOAD":"1","PY_COLORS":"0"}
            cmd=[sys.executable,"-m","pytest","-p","pytester","-q","--junitxml=results.xml","test_case.py"]
            ret=subprocess.run(cmd,cwd=work,env=env,text=True,capture_output=True,timeout=90)
            if mode=="reference" and group=="luna1":
                (P/"pytest-reference-error.txt").write_text("\n".join(l for l in ret.stdout.splitlines() if "ERROR:" in l or "must be" in l or "error:" in l or "malformed" in l)[:2500])
            records={}
            for case in ET.parse(work/"results.xml").getroot().iter("testcase"):
                err=next((c for c in case if c.tag in ("error","failure","skipped")),None)
                records[case.get("name")]=("passed" if err is None else (err.get("message") or err.tag)[:450])
            results[mode][group]=records
            print(mode,group,sum(v=="passed" for v in records.values()),len(records),flush=True)
(P/"pytest-execution.json").write_text(json.dumps(results,indent=2))
