"""Run one official S3 evaluation using the authenticated host CLI and offline containers."""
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
wheel = next((project/".bootstrap").glob("luna-s3-*/coverage310/coverage-7.8.2-cp310-*.whl"))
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
            rc,data=container.exec_run(["tar","-C","/testbed","--exclude=.git","-cf","-","."])
            if rc: raise RuntimeError("Could not export the Stage 2 reference state")
            with tarfile.open(fileobj=io.BytesIO(data)) as archive:
                archive.extractall(src,filter="data")
            output=src/"eval_output.json"
            if output.exists():
                raise RuntimeError("Output path is already occupied")
            prompt=prompt_text.replace("/testbed/",str(src)+"/").replace("/tmp/eval_output.json",str(output))
            prompt += "\nThis host invocation has the project venv on PATH. Save the requested JSON in the checkout early. When one valid certificate is ready, finish the task."
            cmd=[str(cli),"exec","--ephemeral","--skip-git-repo-check","--json","-m",self.model,"-c",'model_reasoning_effort="low"',"-s","workspace-write","-C",str(src),"-"]
            env={**os.environ,"PATH":str(project/".venv/bin")+":"+os.environ["PATH"],"PYTHONPATH":str(src/"src")}
            res=subprocess.run(cmd,input=prompt,text=True,cwd=src,capture_output=True,timeout=timeout or 900,env=env)
            if res.returncode or not output.is_file(): raise RuntimeError(f"Local Codex generation failed, exit={res.returncode}")
            raw=output.read_text().strip()
            if raw.startswith("```"): raw="\n".join(raw.splitlines()[1:-1])
            entries=json.loads(raw)["certificates"]
            if set(entries)!={s.spec_id for s in task.surviving_specs}: raise ValueError("Spec ID mismatch")
            usage={}
            for line in res.stdout.splitlines():
                event=json.loads(line)
                if event.get("type")=="turn.completed":
                    for k,v in (event.get("usage") or {}).items():
                        if isinstance(v,int): usage[k]=usage.get(k,0)+v
            logging.info("Host CLI %s completed model=%s instance=%s",version,self.model,task.instance_id)
            return BaselineResult(task.instance_id,self.name,self.model,version,raw,{k:SpecCertificate.from_dict(v) for k,v in entries.items()},usage,time.monotonic()-start)

def adapter(baseline_cfg,agent_env_vars,max_steps=None):
    assert baseline_cfg.name=="local_codex" and baseline_cfg.model==model
    return HostCodex("local_codex",model,version,{}, {},max_steps=None)
stage2._create_adapter=adapter
iid="pytest-dev__pytest.68016f0e.raises_group.c28bf36a.lv1"
with tempfile.TemporaryDirectory(prefix="luna-s3-config-") as tmp:
    config=Path(tmp)/"eval.toml"
    config.write_text((project/"config_eval.toml").read_text()+f'\n[eval_pipeline.baseline.local_codex]\nadapter="codex"\nagent_config="codex"\nmodel="{model}"\ntool_version="{version}"\n')
    subset=Path(tmp)/"subset.tsv"
    subset.write_text(iid+"\tS3\n")
    sys.argv=[sys.argv[0],"--config-path",str(config),"--baseline","local_codex","--instance-ids",iid,"--spec-subset",str(subset),"--mutation-output","data/full_set.jsonl","--harness-form","factory_oracle","--egress","api_only","--max-agent-steps","0","--n-concurrent","1","--timeout","900","--tag","local_luna_S3","--stages","1","2","3","4","5"]
    main()
run_dir=Path((project/"SC-align/eval_output/latest_run.txt").read_text().strip())
stats=json.loads((run_dir/"pipeline_stats.json").read_text())
summary=json.loads((run_dir/"eval_reports/summary.json").read_text())
groups=json.loads((run_dir/"eval_reports/per_baseline.json").read_text())
if not (stats["stages_run"]==[1,2,3,4,5] and stats["total_tasks"]==1 and stats["total_baseline_results"]==1 and stats["total_proof_results"]>=2 and summary["spec_subset"]["certs_scored"]==1 and any(model in k for k in groups)):
    raise RuntimeError(f"Single-spec acceptance failed: {stats}, {summary['spec_subset']}, {list(groups)}")
print("VERIFIED",run_dir)
