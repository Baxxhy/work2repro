from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import json,subprocess,tempfile
P=Path(__file__).resolve().parent
common="""Write compilable xUnit acceptance tests for the supplied CoreWCF feature, to be added to the existing CoreWCF.Http.Tests project. The only requested change is a new C# test source file. Provide any required service, contract and startup declarations in that file or use existing test helper APIs. Use namespace PathProbe and name the main test class GeneratedTests. Output a JSON object with a single string field source. No tools. The following fragment comes from an unrelated existing HTTP test and shows fixture APIs; it does not specify expected feature behavior.\n""" + (P/"fixture.txt").read_text()
spec={"CoreWCF":"When a concrete service with no parameterless constructor is exposed with IServiceBuilder.AddService but its registration in IServiceCollection has been omitted, include the identity of the problematic concrete service type in the error. The developer needs to be able to tell which service failed to activate."}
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
