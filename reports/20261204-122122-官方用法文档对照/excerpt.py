import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import subprocess

base=Path(__file__).resolve().parent
jobs={"u17":"marker","u28":"alias","u43":"marker","u64":"alias"}
specs={"marker":"When strict_markers is enabled, marker names used in -m expressions are validated against registered markers.","alias":"Plugins can register alternative names for configuration options with Parser.addini(..., aliases=[...]). The canonical name always takes precedence if both the canonical name and an alias are specified in the configuration file."}

def run(job):
    arm,job=job
    folder=base/arm/job/"work"
    (folder/"run-tests").write_text('#!/bin/sh\nlibdir=$(cd "$(dirname "$0")/../lib" && pwd)\nexport PYTHONPATH="$libdir" PYTEST_DISABLE_PLUGIN_AUTOLOAD=1\nexec python3 -m pytest -p pytester -q "$@"\n')
    (folder/"run-tests").chmod(0o755)
    prompt="Review test_generated.py against this feature requirement: "+specs[jobs[job]]+"\nUse your shell to execute ./run-tests test_generated.py, diagnose and correct test issues when warranted. If the software violates the requirement keep a revealing test. You may re-run and edit test_generated.py. Treat the product as a black box. Stay within this working directory, do not read installed source or adjacent experiments. Conclude with the verdict and reason."
    if arm=="excerpt":
        prompt+=" Official configuration guide, pytest 9.2.0, reference/customize.rst: the native TOML configuration table in pyproject.toml is [tool.pytest]. The INI-compatible table is [tool.pytest.ini_options]."
    if arm=="docs":
        prompt+=" The official pytest 9.2.0 user documentation is available in docs/ for consultation."
    cmd=["/root/.local/bin/codex","exec","--model","gpt-6-luna","--skip-git-repo-check","--ignore-user-config","--ignore-rules","--ephemeral","-s","workspace-write","-c",'model_reasoning_effort="medium"',"-c",'web_search="disabled"',"-c","features.multi_agent=false","-c","features.apps=false","--json","-o",str(folder/"verdict.txt"),"-"]
    r=subprocess.run(cmd,input=prompt,cwd=folder,capture_output=True,text=True,timeout=1500)
    r.check_returncode()
    events=[json.loads(l) for l in r.stdout.splitlines() if l.startswith("{")]
    actions=[e["item"] for e in events if e.get("type")=="item.completed" and e.get("item",{}).get("type") in {"command_execution","file_change"}]
    (base/f"live-{job}-{arm}.json").write_text(json.dumps(dict(actions=actions,source=(folder/"test_generated.py").read_text(),reason=(folder/"verdict.txt").read_text()),indent=2))
    print(job,len(actions),flush=True)
with ThreadPoolExecutor(4) as pool:list(pool.map(run,[("excerpt",j) for j in ("u17","u43")]))
