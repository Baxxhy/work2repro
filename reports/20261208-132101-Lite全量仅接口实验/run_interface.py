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
            from interface_prompt import declarations, make_prompt
            surviving = task.surviving_specs[0]
            sid = surviving.spec_id
            key = f"{task.instance_id}/{sid}"
            versions = json.loads(Path(__file__).with_name("lite_version_constraints.json").read_text()).get(key, "Use APIs compatible with the benchmark checkout and its preinstalled dependencies.")
            signatures = []
            for mapping in surviving.spec["code_mapping"]:
                if mapping["function"] == "module-level import":
                    continue
                rc, data = container.exec_run(["cat", "/testbed/" + mapping["file"]])
                if rc:
                    raise RuntimeError("Could not extract target declaration")
                signatures.extend(declarations(data.decode(), mapping))
            signatures = list(dict.fromkeys(signatures))
            assert signatures
            guide = (project/"SC-align/factory_oracle_harness_guide.md").read_text()
            prompt = make_prompt(surviving.spec, surviving.case_contract, signatures, versions, guide)
            audit = Path(os.environ["SPEC_INTERFACE_AUDIT"])
            stem = task.instance_id + "_" + sid
            (audit / (stem+".prompt.txt")).write_text(prompt)
            final = Path(tmp) / "final.json"
            schema = Path(tmp) / "certificate.schema.json"
            def obj(properties):
                return {"type":"object", "properties":properties, "required":list(properties), "additionalProperties":False}
            fields = obj({key:{"type":"string"} for key in ("description","code")})
            schema.write_text(json.dumps(obj({"certificates":obj({sid:fields})})))

            cmd=[str(cli),"exec","--ephemeral","--skip-git-repo-check","--json","-m",self.model,"-c",'model_reasoning_effort="low"',"-s","read-only","--disable","shell_tool","--disable","unified_exec","--disable","multi_agent","--disable","plugins","-c",'web_search="disabled"',"-C",str(src),"--output-schema",str(schema),"-o",str(final),"-"]
            env={**os.environ,"PATH":str(project/".venv/bin")+":"+os.environ["PATH"],"PYTHONPATH":str(src/"src")}
            try:
                res=subprocess.run(cmd,input=prompt,text=True,cwd=src,capture_output=True,timeout=timeout or 1800,env=env)
                stdout=res.stdout
                status=f"exit={res.returncode}"
            except subprocess.TimeoutExpired as exc:
                stdout=exc.stdout or ""
                if isinstance(stdout,bytes): stdout=stdout.decode(errors="replace")
                status="timeout"
            kinds = []
            for line in stdout.splitlines():
                event = json.loads(line)
                if event.get("type","").startswith("item."):
                    kinds.append(event["item"]["type"])
            (audit / (stem+".events.json")).write_text(json.dumps(kinds))
            if set(kinds) - {"agent_message","reasoning"}:
                raise RuntimeError(f"Non-text event during interface-only generation: {kinds}")
            reasons=[]
            for candidate in (final,):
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
