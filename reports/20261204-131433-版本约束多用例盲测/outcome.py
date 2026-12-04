import json,re,subprocess,tempfile
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
root=Path(__file__).resolve().parent
tasks=json.loads((root/"clarified.json").read_text())
def run(i):
    prompt=tasks[i]+" Generate a compact acceptance suite for packaging.specifiers.Specifier(spec).contains(candidate, prereleases=True). Choose up to 8 representative checks. Respond only with a JSON object containing cases, an array of objects with spec and candidate strings and expected outcome (a boolean or the exception class name as a string). Use no tools."
    with tempfile.TemporaryDirectory() as t:
        out=Path(t)/"result"
        args=["/root/.local/bin/codex","exec","--skip-git-repo-check","--ignore-user-config","--ignore-rules","--ephemeral","--model","gpt-6-luna","-s","read-only","-c",'model_reasoning_effort="medium"',"-c",'web_search="disabled"',"-c","features.multi_agent=false","-c","features.apps=false","--json","-o",str(out),"-"]
        r=subprocess.run(args,input=prompt,capture_output=True,cwd=t,text=True,timeout=1200)
        r.check_returncode()
        actions=[json.loads(l) for l in r.stdout.splitlines() if l.startswith("{")]
        assert not any(x.get("item",{}).get("type") in ("command_execution","web_search","mcp_tool_call") for x in actions)
        raw=out.read_text(); (root/f"raw-outcome-{i+1:02}.txt").write_text(raw); data,_=json.JSONDecoder().raw_decode(raw[raw.index("{"):])
        assert isinstance(data["cases"],list)
        (root/f"outcome-{i+1:02}.json").write_text(json.dumps(data,indent=2))
with ThreadPoolExecutor(4) as ex:list(ex.map(run,range(len(tasks))))
