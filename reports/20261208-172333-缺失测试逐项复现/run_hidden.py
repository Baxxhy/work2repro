"""Run the official Lite evaluation using the authenticated host CLI and offline containers."""
import io
import json
import logging
import os
from pathlib import Path
import subprocess
import sys
import tarfile
import tempfile
import time

project = Path(__file__).resolve().parent.parent
os.chdir(project)
sys.path[:0] = [str(project), str(project / "SC-align")]
os.environ.pop("DOCKER_CONTEXT", None)
os.environ["DOCKER_HOST"] = "unix:///run/mutate-docker.sock"
os.environ["HF_HUB_OFFLINE"] = "1"
assert subprocess.check_output(["docker","info","--format","{{.DockerRootDir}}"],text=True).strip()=="/root/lby-docker/testexplora-engine"
from docker.models.containers import ContainerCollection
from featurebench.harness.container import copy_to_container
from eval_pipeline.stages import stage2_baseline_execution as stage2
from eval_pipeline.models import BaselineResult, SpecCertificate
from eval_pipeline.adapters.codex import CodexAdapter
from eval_pipeline.run import main
from mutation_pipeline.docker_runner import MutationDockerRunner

cli = Path.home()/".local/bin/codex"
model = "gpt-6-luna"
wheel_dir = project/"local-runner/lite-wheels"
version = subprocess.check_output([cli,"--version"],text=True).strip()

# Scope these integrations to this one pipeline process.
native_run = ContainerCollection.run
def offline_run(self, image, *args, **kwargs):
    kwargs["network_mode"]="none"
    container=native_run(self,image,*args,**kwargs)
    container.reload()
    assert container.attrs["HostConfig"]["NetworkMode"]=="none"
    return container
ContainerCollection.run=offline_run
stage2.BaselineExecutor._start_egress=lambda self, baselines: None

native_replay=MutationDockerRunner.run_factory_oracle
def offline_replay(self,container,*args,**kwargs):
    rc,abi=container.exec_run(["/opt/miniconda3/envs/testbed/bin/python","-c","import sys;print('cp%d%d'%sys.version_info[:2])"])
    if rc: raise RuntimeError("testbed Python unavailable")
    wheel=next(wheel_dir.glob("coverage-7.8.2-"+abi.decode().strip()+"-*.whl"))
    dest="/tmp/"+wheel.name
    copy_to_container(container,str(wheel),dest)
    rc,out=container.exec_run(["/opt/miniconda3/envs/testbed/bin/python","-m","pip","install","--no-index","--no-deps",dest])
    if rc: raise RuntimeError(out.decode()[-1000:])
    return native_replay(self,container,*args,**kwargs)
MutationDockerRunner.run_factory_oracle=offline_replay

class HostCodex(CodexAdapter):
    def enforced_max_steps(self):
        return None

    def run(self,container,task,prompt_text,timeout,*,resume_from=None):
        start=time.monotonic()
        with tempfile.TemporaryDirectory(prefix="specguard-luna-") as tmp:
            src=Path(tmp)/"testbed"
            src.mkdir()
            import site
            from mask_view import mask
            surviving = task.surviving_specs[0]
            sid = surviving.spec_id
            rc,data=container.exec_run(["tar","-C","/testbed","--exclude=.git","--exclude=__pycache__","--exclude=*.pyc","--exclude=*.so","--exclude=*.whl","--exclude=build","--exclude=dist","--exclude=_build","--exclude=.coverage","-cf","-","."])
            if rc: raise RuntimeError("Could not export reference checkout")
            with tarfile.open(fileobj=io.BytesIO(data)) as archive:
                archive.extractall(src,members=(m for m in archive if m.isfile() or m.isdir()),filter="data")
            hidden = mask(src,surviving.spec)
            audit = Path(os.environ["SPEC_INTERFACE_AUDIT"])
            stem = task.instance_id+"_"+sid
            (audit/(stem+".mask.json")).write_text(json.dumps(hidden))
            import shutil
            shutil.copyfile(project/"SC-align/factory_oracle_harness_guide.md",src/"factory_oracle_harness_guide.md")
            job_tmp=Path(tmp)/"agent-tmp"
            job_tmp.mkdir()
            prompt=prompt_text
            (audit/(stem+".prompt.txt")).write_text(prompt)
            empty=Path(tmp)/"client"
            empty.mkdir()
            cmd=[str(cli),"exec","--ephemeral","--skip-git-repo-check","--json","-m",self.model,"-c",'model_reasoning_effort="low"',"-s","read-only","--disable","shell_tool","--disable","unified_exec","--disable","multi_agent","--disable","plugins","-c",'web_search="disabled"',"-C",str(empty),"-"]
            # Configure the isolated shell as this run's only MCP server.
            import tomllib
            cfg = Path.home()/".codex/config.toml"
            settings = tomllib.loads(cfg.read_text()) if cfg.exists() else {}
            overrides=["-c",'mcp_servers.masked.tools.project_shell.approval_mode="approve"']
            for name in settings.get("mcp_servers",{}):
                overrides.extend(["-c",f"mcp_servers.{name}.enabled=false"])
            settings={"command":sys.executable,"args":[str(Path(__file__).with_name("masked_shell.py"))],
                      "env":{"MASKED_PROJECT":str(src),"MASKED_TMP":str(job_tmp),"MASKED_SITE":site.getsitepackages()[0]}}
            for k,v in settings.items():
                if k=="env":
                    for envkey,envval in v.items(): overrides.extend(["-c","mcp_servers.masked.env."+envkey+"="+json.dumps(envval)])
                else: overrides.extend(["-c","mcp_servers.masked."+k+"="+json.dumps(v)])
            cmd[-1:-1]=overrides
            env=os.environ.copy()
            try:
                res=subprocess.run(cmd,input=prompt,text=True,cwd=empty,capture_output=True,timeout=timeout or 1800,env=env)
                stdout=res.stdout
                status=f"exit={res.returncode}"
            except subprocess.TimeoutExpired as exc:
                stdout=exc.stdout or ""
                if isinstance(stdout,bytes): stdout=stdout.decode(errors="replace")
                status="timeout"
            (audit/(stem+".trace.jsonl")).write_text(stdout)
            output_file=job_tmp/"eval_output.json"
            if output_file.is_file():
                (audit/(stem+".delivery.json")).write_text(json.dumps({"size":output_file.stat().st_size,"prefix":output_file.read_bytes()[:100].decode(errors="replace")}))
            kinds = []
            for line in stdout.splitlines():
                event = json.loads(line)
                if event.get("type","").startswith("item."):
                    item=event["item"]
                    if item["type"]=="mcp_tool_call":
                        if item.get("server")!="masked" or item.get("tool")!="project_shell":
                            raise RuntimeError("Unexpected tool call")
                    kinds.append(item["type"])
            (audit / (stem+".events.json")).write_text(json.dumps(kinds))
            if set(kinds) - {"agent_message","reasoning","mcp_tool_call","error"}:
                raise RuntimeError(f"Non-text event during interface-only generation: {kinds}")
            reasons=[]
            for candidate in (job_tmp/"eval_output.json",):
                if not candidate.is_file():
                    reasons.append(f"{candidate.name}:missing")
                    continue
                try:
                    raw=candidate.read_text().strip()
                    if raw.startswith("```") and raw.endswith("```"):
                        raw="\n".join(raw.splitlines()[1:-1])
                    entries=json.loads(raw)["certificates"]
                    if set(entries)!={sid} or not isinstance(entries[sid]["code"],str) or not entries[sid]["code"].strip():
                        raise ValueError("invalid certificate")
                    logging.info("Certificate %s/%s from %s (%s)",task.instance_id,sid,candidate.name,status)
                    break
                except (ValueError,KeyError,TypeError) as err:
                    reasons.append(f"{candidate.name}:{err}")
            else:
                messages=[]
                for line in stdout.splitlines():
                    try:
                        item=json.loads(line).get("item",{})
                    except ValueError:
                        continue
                    if item.get("type")=="mcp_tool_call" and "requires approval" in str(item.get("error")):
                        messages.append("masked project shell requires approval")
                        break
                for line in stdout.splitlines():
                    try: event=json.loads(line)
                    except ValueError: continue
                    if event.get("type") in ("error","turn.failed"):
                        import re
                        msg=str(event.get("message") or event.get("error") or "")
                        messages.append(re.sub(r"https?://\S+|sk-[\w-]+","[redacted]",msg)[:350])
                raise RuntimeError(f"{task.instance_id}/{sid}: {status}; {reasons}; provider={messages[-1:]}")
            if set(entries)!={s.spec_id for s in task.surviving_specs}: raise ValueError("Spec ID mismatch")
            usage={}
            for line in stdout.splitlines():
                try: event=json.loads(line)
                except ValueError: continue
                if event.get("type")=="turn.completed":
                    for k,v in (event.get("usage") or {}).items():
                        if isinstance(v,int): usage[k]=usage.get(k,0)+v
            logging.info("Host CLI %s completed model=%s instance=%s",version,self.model,task.instance_id)
            return BaselineResult(task.instance_id,self.name,self.model,version,raw,{k:SpecCertificate.from_dict(v) for k,v in entries.items()},usage,time.monotonic()-start)

def adapter(baseline_cfg,agent_env_vars,max_steps=None):
    assert baseline_cfg.name=="local_codex" and baseline_cfg.model==model
    return HostCodex("local_codex",model,version,{}, {},max_steps=None)
stage2._create_adapter=adapter

out=Path(os.environ["SPEC_INTERFACE_OUT"])
out.mkdir(parents=True,exist_ok=True)
config=out/"config.toml"
config.write_text((project/"config_eval.toml").read_text()+f'\n[eval_pipeline.baseline.local_codex]\nadapter="codex"\nagent_config="codex"\nmodel="{model}"\ntool_version="{version}"\n')
config.chmod(0o600)
args=["--config-path",str(config),"--baseline","local_codex","--spec-subset","data/lite_set.tsv","--mutation-output","data/full_set.jsonl","--output-dir",str(out),"--harness-form","factory_oracle","--egress","api_only","--max-agent-steps","0","--n-concurrent","6","--timeout","1800","--tag","luna_lite"]
if len(sys.argv)>1:
    args+=sys.argv[1:]
else:
    args+=["--stages","1","2","3","4","5"]
sys.argv=[sys.argv[0],*args]
main()
