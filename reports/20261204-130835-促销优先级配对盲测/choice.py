import json,re,subprocess,tempfile
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
root=Path(__file__).resolve().parent
tasks=json.loads((root/"blind.json").read_text())
def run(i):
    prompt="An order can receive a fixed $10 discount (priority 1) and a 20% discount (priority 4). Both apply to the running order total, and higher numeric priority applies first. Amounts cannot become negative. Design ONE acceptance test for promotion ordering. Choose a positive whole-dollar price for one product. No tax, shipping or other items. Return only JSON with integer fields price_dollars and expected_cents and a short reason. Use no tools."
    with tempfile.TemporaryDirectory() as t:
        out=Path(t)/"result"
        args=["/root/.local/bin/codex","exec","--skip-git-repo-check","--ignore-user-config","--ignore-rules","--ephemeral","--model","gpt-6-luna","-s","read-only","-c",'model_reasoning_effort="medium"',"-c",'web_search="disabled"',"-c","features.multi_agent=false","-c","features.apps=false","--json","-o",str(out),"-"]
        r=subprocess.run(args,input=prompt,capture_output=True,cwd=t,text=True,timeout=1200)
        r.check_returncode()
        actions=[json.loads(l) for l in r.stdout.splitlines() if l.startswith("{")]
        assert not any(x.get("item",{}).get("type") in ("command_execution","web_search","mcp_tool_call") for x in actions)
        raw=out.read_text(); data,_=json.JSONDecoder().raw_decode(raw[raw.index("{"):])
        (root/f"choice-{i+1:02}.json").write_text(json.dumps(data,indent=2))
with ThreadPoolExecutor(4) as ex:list(ex.map(run,range(4)))
