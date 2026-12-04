from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import json
import subprocess
import tempfile

p=Path(__file__).resolve().parent
def run(job):
    task,arm=job
    story=json.loads((p/"inputs.json").read_text())[task][arm]
    prompt="Act as a software acceptance tester. Write one concrete black-box acceptance scenario for this feature, with setup, actions and exact expected outcomes. Choose representative data if needed. Flag any assumption. Answer in English, plain text. Use no tools.\n"+story
    with tempfile.TemporaryDirectory() as tmp:
        ans=Path(tmp)/"ans"
        cmd=["/root/.local/bin/codex","exec","--model","gpt-6-luna","--skip-git-repo-check","--ignore-user-config","--ignore-rules","--ephemeral","-s","read-only","-c",'model_reasoning_effort="medium"',"-c",'web_search="disabled"',"-c","features.multi_agent=false","-c","features.apps=false","--json","-o",str(ans),"-"]
        r=subprocess.run(cmd,input=prompt,cwd=tmp,capture_output=True,text=True,timeout=1000)
        r.check_returncode()
        ev=[json.loads(l) for l in r.stdout.splitlines() if l.startswith("{")]
        assert not any(e.get("item",{}).get("type") in ("command_execution","web_search","mcp_tool_call") for e in ev)
        (p/f"scenario-{task}-{arm}.txt").write_text(ans.read_text())
with ThreadPoolExecutor(4) as ex:list(ex.map(run,[(str(i),arm) for i in range(15,19) for arm in ("story","scenario")]))
