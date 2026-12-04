import json,re,subprocess,tempfile
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
root=Path(__file__).resolve().parent
tasks=json.loads((root/"blind.json").read_text())
def run(job):
    arm,i=job
    prompt="Complete this black-box store acceptance scenario from its requirements. For each <amountN>, infer the expected signed amount in integer USD cents. Return only JSON with key cents containing the amounts in numbered order, and key reason with a short calculation. Use no tools.\n"+tasks[i]
    prompt+="\nDouble-check each amount against the requirement, including its sign and agreement with your calculation."
    if arm=="review":
        prompt+="\nPrevious draft to review and correct if needed: "+(root/f"pred-{i+1:02}.json").read_text()
    with tempfile.TemporaryDirectory() as t:
        out=Path(t)/"result"
        args=["/root/.local/bin/codex","exec","--skip-git-repo-check","--ignore-user-config","--ignore-rules","--ephemeral","--model","gpt-6-luna","-s","read-only","-c",'model_reasoning_effort="medium"',"-c",'web_search="disabled"',"-c","features.multi_agent=false","-c","features.apps=false","--json","-o",str(out),"-"]
        r=subprocess.run(args,input=prompt,capture_output=True,cwd=t,text=True,timeout=1200)
        r.check_returncode()
        actions=[json.loads(l) for l in r.stdout.splitlines() if l.startswith("{")]
        assert not any(x.get("item",{}).get("type") in ("command_execution","web_search","mcp_tool_call") for x in actions)
        raw=out.read_text(); data,_=json.JSONDecoder().raw_decode(raw[raw.index("{"):])
        assert isinstance(data["cents"],list) and all(type(n) is int for n in data["cents"])
        (root/f"{arm}-{i+1:02}.json").write_text(json.dumps(data,indent=2))
with ThreadPoolExecutor(4) as ex:list(ex.map(run,[(arm,i) for i in range(len(tasks)) for arm in ("fresh","review")]))
