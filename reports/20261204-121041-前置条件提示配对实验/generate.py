from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import json,subprocess,tempfile
P=Path(__file__).resolve().parent
common="""Write an executable acceptance test module in Python for pytest 9.2.0. Return only JSON with a string field source. The outer test suite enables the built-in pytester plugin; you may use pytester, tmp_path, subprocess and the normal public API. Use no tools. Run the installed product. Create all test fixtures in temporary directories."""
spec={"marker":"When strict_markers is enabled, marker names used in -m expressions are validated against registered markers.","alias":"Plugins can register alternative names for configuration options with Parser.addini(..., aliases=[...]). The canonical name always takes precedence if both the canonical name and an alias are specified in the configuration file."}
def generate(job):
    policy,n,arm=job
    with tempfile.TemporaryDirectory() as tmp:
        out=Path(tmp)/"answer"
        cmd=["/root/.local/bin/codex","exec","--model","gpt-6-luna","--skip-git-repo-check","--ignore-user-config","--ignore-rules","--ephemeral","-s","read-only","-c",'model_reasoning_effort="medium"',"-c",'web_search="disabled"',"-c","features.multi_agent=false","-c","features.apps=false","--json","-o",str(out),"-"]
        ret=subprocess.run(cmd,input=common+"\n"+spec[policy]+("\nConfirm that the preconditions required by the requirement actually hold." if arm=="hint" else ""),cwd=tmp,text=True,capture_output=True,timeout=1500)
        if ret.returncode: raise RuntimeError(ret.stderr[-800:])
        ev=[json.loads(l) for l in ret.stdout.splitlines() if l.startswith("{")]
        assert not any(e.get("item",{}).get("type") in ("command_execution","web_search","mcp_tool_call") for e in ev)
        (P/f"{policy}-{arm}-{n}.json").write_text(out.read_text())
        print(policy,n,flush=True)

if __name__=="__main__":
    with ThreadPoolExecutor(4) as e:list(e.map(generate,[(p,n,a) for n in (1,2) for a in ("plain","hint") for p in spec]))
