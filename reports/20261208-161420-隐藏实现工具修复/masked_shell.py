"""Stdio tool serving a shell with only the prepared project and an offline runtime."""
import json
import os
import subprocess
import sys
from pathlib import Path

def shell(cmd):
    src = os.environ["MASKED_PROJECT"]
    site = os.environ["MASKED_SITE"]
    mounts = ["--ro-bind", "/usr/bin", "/usr/bin","--ro-bind","/usr/lib","/usr/lib",
              "--symlink","usr/bin","/bin","--symlink","usr/lib","/lib","--symlink","usr/lib64","/lib64"]
    if Path("/usr/lib64").exists():
        mounts += ["--ro-bind","/usr/lib64","/usr/lib64"]
    mounts += ["--tmpfs","/usr/lib/python3/dist-packages","--ro-bind",site,"/deps"]
    # Do not expose an installed second copy of a benchmark project.
    for p in Path(site).iterdir():
        if p.is_dir() and p.name.lower().split('-')[0] in {"metaflow","astropy","matplotlib","mlflow","seaborn","pandas","pydantic","hatch","pytest","_pytest","mypy","sklearn","sphinx","sympy"}:
            mounts += ["--tmpfs","/deps/"+p.name]
    args=["bwrap","--unshare-net","--unshare-pid","--die-with-parent","--new-session","--clearenv",*mounts,
          "--dev","/dev","--bind",os.environ["MASKED_TMP"],"/tmp","--bind",src,"/testbed","--chdir","/testbed",
          "--setenv","PATH","/usr/bin:/bin","--setenv","HOME","/tmp","--setenv","PYTHONPATH","/testbed:/testbed/src:/testbed/lib:/deps",
          "/bin/bash","-c",cmd]
    res=subprocess.run(args,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=45)
    return f"exit={res.returncode}\n"+res.stdout[:20000].decode(errors="replace")

def main():
    for line in sys.stdin:
        req=json.loads(line)
        if 'id' not in req: continue
        method=req.get('method'); result={}
        if method=='initialize':
            result={"protocolVersion":req['params']['protocolVersion'],"capabilities":{"tools":{}},"serverInfo":{"name":"masked-project","version":"1"}}
        elif method=='tools/list':
            result={"tools":[{"name":"project_shell","description":"Run a bash command in /testbed.","inputSchema":{"type":"object","properties":{"command":{"type":"string"}},"required":["command"]}}]}
        elif method=='tools/call':
            try:
                output=shell(req['params']['arguments']['command'])
            except Exception as e:
                output=str(e)
            result={"content":[{"type":"text","text":output}]}
        print(json.dumps({"jsonrpc":"2.0","id":req["id"],"result":result}),flush=True)
if __name__=='__main__': main()
