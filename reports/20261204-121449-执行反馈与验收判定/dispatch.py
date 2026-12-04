from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import json
import subprocess
import tempfile
import re

here = Path(__file__).resolve().parent
previous = next(here.parent.glob("20261204-121041-*"))
specs = {"marker":"When strict_markers is enabled, marker names used in -m expressions are validated against registered markers.",
         "alias":"Plugins can register alternative names for configuration options with Parser.addini(..., aliases=[...]). The canonical name always takes precedence if both the canonical name and an alias are specified in the configuration file."}
policy = """Review this generated acceptance test for pytest 9.2.0 and its execution log from the current software. The requirement defines expected behavior. Decide if the test needs correction, the software appears to violate the requirement, the test is adequate, or evidence is insufficient. You may retain the test. Return JSON with fields verdict (test_issue, product_issue, adequate, or uncertain), reason and source (complete final executable Python test module). The pytester plugin is enabled. No tools."""
def revise(row):
    name, mode = row["sample"], row["mode"]
    if (here/f"{name}-{mode}.json").exists(): return
    original = json.loads((previous / (name+".json")).read_text())["source"]
    prompt = "\n\n".join([policy,specs[name.split("-")[0]],original,"Execution log:\n"+row["output"]])
    with tempfile.TemporaryDirectory() as tmp:
        out = Path(tmp)/"result"
        cmd = ["/root/.local/bin/codex","exec","--model","gpt-6-luna","--skip-git-repo-check","--ignore-user-config","--ignore-rules","--ephemeral","-s","read-only","-c",'model_reasoning_effort="medium"',"-c",'web_search="disabled"',"-c","features.multi_agent=false","-c","features.apps=false","--json","-o",str(out),"-"]
        r = subprocess.run(cmd,input=prompt,text=True,cwd=tmp,capture_output=True,timeout=1500)
        r.check_returncode()
        events = [json.loads(x) for x in r.stdout.splitlines() if x.startswith("{")]
        assert not any(e.get("item",{}).get("type") in ("command_execution","web_search","mcp_tool_call") for e in events)
        raw=out.read_text().strip()
        (here/f"raw-{name}-{mode}.txt").write_text(raw)
        data,_=json.JSONDecoder().raw_decode(raw[raw.index("{"):])
        assert isinstance(data["source"],str) and data["verdict"] in {"test_issue","product_issue","adequate","uncertain"}
        (here/f"{name}-{mode}.json").write_text(json.dumps(data,indent=2))
        print(name,mode,flush=True)
if __name__=="__main__":
    rows=json.loads((previous/"execution.json").read_text())
    with ThreadPoolExecutor(4) as pool:
        list(pool.map(revise,rows))
