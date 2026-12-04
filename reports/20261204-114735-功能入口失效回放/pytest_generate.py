from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import json,subprocess,tempfile
P=Path(__file__).resolve().parent
common="""Write an executable acceptance test module in Python for pytest 9.2.0. Return only JSON with a string field source. The outer test suite enables the built-in pytester plugin; you may use pytester, tmp_path, subprocess and the normal public API. Use no tools. Run the installed product. Create all test fixtures in temporary directories."""
spec={"pytest":"Add support for configuring pytest through pytest.toml and .pytest.toml with a native [pytest] table. When discovering project configuration, either of these names takes priority over pytest.ini, even if the TOML file is empty. Current pytest.ini projects without such a file should continue working."}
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
