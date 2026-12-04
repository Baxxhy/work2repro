"""Replay two feature requirements with paired public inputs on pytest 9.2.0."""
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

import pytest

assert pytest.__version__ == "9.2.0"
cases = []
for registered in (False, True):
    ini = "[pytest]\n" + ("markers =\n    billing: example\n" if registered else "")
    cases.append(("registered-" + str(registered), ini, "", "def test_dummy(): pass\n",
                  ["--strict-markers", "-m", "billing"], 5 if registered else 4))
for options, expected in [("oldname = OLD", "OLD"), ("newname = NEW", "NEW"),
                          ("newname = NEW\noldname = OLD", "NEW"),
                          ("oldname = OLD\nnewname = NEW", "NEW")]:
    plugin = "def pytest_addoption(parser):\n    parser.addini('newname','example',aliases=['oldname'])\n"
    test = f"def test_value(pytestconfig):\n    assert pytestconfig.getini('newname') == {expected!r}\n"
    cases.append((options.replace("\n", " / "), "[pytest]\n" + options + "\n", plugin, test, [], 0))

results = []
for name, ini, plugin, test, args, expected in cases:
    with tempfile.TemporaryDirectory() as temp:
        root = Path(temp)
        for filename, body in [("pytest.ini", ini), ("conftest.py", plugin), ("test_example.py", test)]:
            (root / filename).write_text(body)
        r = subprocess.run([sys.executable, "-m", "pytest", "-q", *args], cwd=root,
                           env={**os.environ, "PYTEST_DISABLE_PLUGIN_AUTOLOAD": "1", "PYTEST_ADDOPTS": ""},
                           capture_output=True, text=True, timeout=30)
        results.append(dict(case=name, expected=expected, actual=r.returncode, output=(r.stdout+r.stderr).replace(temp,"<project>")))
print(json.dumps(results, ensure_ascii=False, indent=2))
assert all(r["expected"] == r["actual"] for r in results)
