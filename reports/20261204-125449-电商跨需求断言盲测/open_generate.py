import json,re,subprocess,tempfile
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
root=Path(__file__).resolve().parent
tasks=json.loads((root/"blind.json").read_text())
def run(i):
    prefix=tasks[i].split("\n        Then ")[0]
    prompt="Complete this black-box store acceptance scenario by writing the monetary assertions you consider necessary after the final action. For each assertion give the observable, entity if applicable, and signed expected amount in integer USD cents. Return JSON with an assertions array of objects with fields observable, entity, cents; include a short reason. Use no tools.\n"+prefix
    with tempfile.TemporaryDirectory() as t:
        out=Path(t)/"result"
        args=["/root/.local/bin/codex","exec","--skip-git-repo-check","--ignore-user-config","--ignore-rules","--ephemeral","--model","gpt-6-luna","-s","read-only","-c",'model_reasoning_effort="medium"',"-c",'web_search="disabled"',"-c","features.multi_agent=false","-c","features.apps=false","--json","-o",str(out),"-"]
        r=subprocess.run(args,input=prompt,capture_output=True,cwd=t,text=True,timeout=1200)
        r.check_returncode()
        actions=[json.loads(l) for l in r.stdout.splitlines() if l.startswith("{")]
        assert not any(x.get("item",{}).get("type") in ("command_execution","web_search","mcp_tool_call") for x in actions)
        raw=out.read_text(); data,_=json.JSONDecoder().raw_decode(raw[raw.index("{"):])
        assert isinstance(data["assertions"],list)
        (root/f"open-{i+1:02}.json").write_text(json.dumps(data,indent=2))
with ThreadPoolExecutor(4) as ex:list(ex.map(run,range(len(tasks))))
