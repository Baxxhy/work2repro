from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import json,subprocess,tempfile
P=Path(__file__).resolve().parent
common="""Write an executable pytest module for the software requirement below. Use the public API of python-dateutil 2.9.0.post0 and Python datetime. Return only a JSON object with a source field containing complete test code. No tools. Choose your own test cases."""
spec={"until":"For dateutil.rrule.rrule, until is an upper bound: the last recurrence is the greatest occurrence less than or equal to until. Do not supply count together with until.",
      "between":"The between(after, before, inc=False) method on a recurrence returns occurrences inside the time interval. When inc=True, either endpoint that is itself an occurrence is included. By default the endpoints are excluded.",
      "exdate":"In dateutil.rrule.rruleset, an explicit exclusion added with exdate removes the date from the generated set even if it matches an inclusion rule (rrule) or an explicitly included date (rdate)."}
def generate(job):
    policy,n=job
    with tempfile.TemporaryDirectory() as tmp:
        out=Path(tmp)/"answer"
        cmd=["/root/.local/bin/codex","exec","--model","gpt-6-luna","--skip-git-repo-check","--ignore-user-config","--ignore-rules","--ephemeral","-s","read-only","-c",'model_reasoning_effort="medium"',"-c",'web_search="disabled"',"-c","features.multi_agent=false","-c","features.apps=false","--json","-o",str(out),"-"]
        ret=subprocess.run(cmd,input=common+"\n"+spec[policy],cwd=tmp,text=True,capture_output=True,timeout=1500)
        if ret.returncode: raise RuntimeError(ret.stderr[-800:])
        ev=[json.loads(l) for l in ret.stdout.splitlines() if l.startswith("{")]
        assert not any(e.get("item",{}).get("type") in ("command_execution","web_search","mcp_tool_call") for e in ev)
        (P/f"{policy}-{n}.json").write_text(out.read_text())
        print(policy,n,flush=True)

if __name__=="__main__":
    with ThreadPoolExecutor(2) as e:list(e.map(generate,[(p,n) for n in (1,2) for p in spec]))
