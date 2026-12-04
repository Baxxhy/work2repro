from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import json,subprocess,tempfile
P=Path(__file__).resolve().parent
common="""Design an acceptance test for the feature request below. Return JSON with setup, actions and expected observations. Write what an engineer would actually do. No tool use. Do not assume access to private project material."""
spec={
"CoreWCF":"Expose the problematic concrete service type in the diagnostic when a service without a parameterless constructor is registered as a service but its dependency-injection registration is missing. The user registers it using IServiceBuilder.AddService but forgets the corresponding IServiceCollection.AddSingleton registration. Today the activation error does not identify the service.",
"ClickHouse":"Support supplying WORKLOAD and RESOURCE definitions through ClickHouse server configuration. Administrators should be able to define workload and resource entities this way."}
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
