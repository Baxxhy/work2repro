from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import json,subprocess,tempfile
P=Path(__file__).resolve().parent
common="From the historical public function documentation below derive a black-box input parameter model for combinatorial testing. List factors with representative concrete levels and any cross-factor constraints. Include each factor's meaning. Do not write tests or assertions. Output JSON only with factors and constraints. No tools."
spec=json.loads((P/'blind.json').read_text())
def generate(job):
    policy,n=job
    with tempfile.TemporaryDirectory() as tmp:
        out=Path(tmp)/"answer"
        cmd=["/root/.local/bin/codex","exec","--model","gpt-6-luna","--skip-git-repo-check","--ignore-user-config","--ignore-rules","--ephemeral","-s","read-only","-c",'model_reasoning_effort="medium"',"-c",'web_search="disabled"',"-c","features.multi_agent=false","-c","features.apps=false","--json","-o",str(out),"-"]
        ret=subprocess.run(cmd,input=common+"\nFunction: "+policy+"\n"+spec[policy],cwd=tmp,text=True,capture_output=True,timeout=1500)
        if ret.returncode: raise RuntimeError(ret.stderr[-800:])
        ev=[json.loads(l) for l in ret.stdout.splitlines() if l.startswith("{")]
        assert not any(e.get("item",{}).get("type") in ("command_execution","web_search","mcp_tool_call") for e in ev)
        (P/f"{policy}-{n}.json").write_text(out.read_text())
        print(policy,n,flush=True)

if __name__=="__main__":
    with ThreadPoolExecutor(3) as e:list(e.map(generate,[(p,n) for n in (1,2,3) for p in spec]))
