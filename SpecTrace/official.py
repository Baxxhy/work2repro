"""Thin integration with the installed SC-align pipeline, including its own control arms."""
import os, sys, json, time, subprocess, traceback
from pathlib import Path
sys.path.append(os.environ["LANGSITE"])
from docker.models.containers import ContainerCollection
from featurebench.harness.container import copy_to_container
from eval_pipeline.stages import stage2_baseline_execution as stage2
from eval_pipeline.models import BaselineResult, SpecCertificate
from eval_pipeline.adapters.codex import CodexAdapter
from eval_pipeline.run import main
from mutation_pipeline.docker_runner import MutationDockerRunner
import runtime_env
from channel import Session, ordinary

root = Path(os.environ["HERE"])
project = Path(os.environ["G"])
method, ref, *stages = sys.argv[1:]
assert method in ("ordinary","trace") and ref in ("gold","mutant")
assert os.environ["DOCKER_HOST"]=="unix:///run/mutate-docker.sock"
assert subprocess.check_output(["docker","info","--format","{{.DockerRootDir}}"],text=True).strip()=="/root/lby-docker"
out=root.parent/(method+"-"+ref)
out.mkdir(exist_ok=True)
model="gpt-6-luna"
version=subprocess.check_output(["codex","--version"],text=True).strip()
runtime_env.enable()
native_run=ContainerCollection.run

def offline(self,image,*args,**kwargs):
    kwargs["network_mode"]="none"
    return native_run(self,image,*args,**kwargs)

ContainerCollection.run=offline
stage2.BaselineExecutor._start_egress=lambda self,baselines:None
replay=MutationDockerRunner.run_factory_oracle

def offline_replay(self,container,*args,**kwargs):
    py="/opt/miniconda3/envs/testbed/bin/python"
    rc,abi=container.exec_run([py,"-c","import sys;print('cp%d%d'%sys.version_info[:2])"])
    if rc: raise RuntimeError("testbed Python unavailable")
    wheel=next((project/"local-runner/lite-wheels").glob("coverage-7.8.2-"+abi.decode().strip()+"-*.whl"))
    dest="/tmp/"+wheel.name
    copy_to_container(container,str(wheel),dest)
    rc,data=container.exec_run([py,"-m","pip","install","--no-index","--no-deps",dest])
    if rc: raise RuntimeError(data.decode()[-1000:])
    return replay(self,container,*args,**kwargs)

MutationDockerRunner.run_factory_oracle=offline_replay

class Agent(CodexAdapter):
    def run(self,container,task,prompt_text,timeout,*,resume_from=None):
        start=time.time()
        container.reload()
        assert container.attrs["HostConfig"]["NetworkMode"]=="none"
        spec,=task.surviving_specs
        sid=spec.spec_id
        dest=out/"raw"/(task.instance_id+"_"+sid)
        dest.mkdir(parents=True,exist_ok=False)
        guide=(project/"SC-align/factory_oracle_harness_guide.md").read_text()
        session=Session(container,dest)
        base=os.getenv("SPECTRACE_BASE") if method=="trace" else None
        if not base:
            (dest/"prompt.txt").write_text(prompt_text)
        try:
            if base:
                from refine import resume
                cache=os.getenv("SPECTRACE_DIAGNOSIS")
                code=resume(session,Path(base)/out.name/"raw"/dest.name,
                            task.instance_id.split('.')[0],spec.spec["text"],spec.case_contract,guide,
                            Path(cache)/out.name/"raw"/dest.name if cache else None)
            elif method=="ordinary":
                code=ordinary(session,prompt_text,guide)
            else:
                from combined import generate, repair_runtime
                pilot=os.environ.get("SPECTRACE_PILOT")
                previous=os.environ.get("SPECTRACE_FINISH")
                if previous or pilot:
                    from restart import with_checkpoint
                    generate=with_checkpoint(generate,Path(previous or pilot)/out.name/"raw"/dest.name,
                                             finish=bool(previous))
                code=generate(session,task.instance_id.split('.')[0],spec.spec["text"],spec.case_contract,guide)
                code=repair_runtime(session,code,spec.spec["text"],spec.case_contract)
            (dest/"final.py").write_text(code)
            cert=SpecCertificate(description=method+" frozen certificate",code=code)
            result=json.dumps({"certificates":{sid:cert.to_dict()}})
            self._write_file_to_container(container,result,"/tmp/eval_output.json")
            return BaselineResult(task.instance_id,self.name,self.model,version,result,{sid:cert},session.cost,time.time()-start)
        except Exception as e:
            (dest/"error.txt").write_text(traceback.format_exc())
            return self._error_result(task,str(e),time.time()-start)

stage2._create_adapter=lambda baseline_cfg,agent_env_vars,max_steps=None: Agent("local_codex",model,version,{}, {},max_steps=max_steps)
config=out/"config.toml"
if not config.exists():
    config.write_text((project/"config_eval.toml").read_text()+f'\n[eval_pipeline.baseline.local_codex]\nadapter="codex"\nagent_config="codex"\nmodel="{model}"\ntool_version="{version}"\n')
args=["--config-path",str(config),"--n-concurrent",os.getenv("JOBS","4")]
if (out/"latest_run.txt").exists():
    args+=["--resume",str(next((out/"runs").iterdir())),"--skip-existing"]
else:
    args+=["--baseline","local_codex","--spec-subset",str(root/"lite10.tsv"),"--mutation-output","data/full_set.jsonl","--output-dir",str(out),"--harness-form","factory_oracle","--egress","api_only","--stage2-reference-state",ref,"--tag",out.name]
sys.argv=[sys.argv[0],*args,"--stages",*(stages or ["1","2"])]
main()
