"""Run in a sibling folder of SpecGuardBench/data on the chosen worker."""
import os,sys,subprocess as sp
from pathlib import Path
os.environ.pop('DOCKER_CONTEXT',None)
os.environ['DOCKER_HOST']='unix:///run/mutate-docker.sock'
assert sp.check_output(['docker','info','--format','{{.DockerRootDir}}'],text=True).strip()=='/root/lby-docker'
image='sha256:6d4e96aa005ff35925cd2d374fa12c71cd025d789b3b298b903107b08325f307'
cmd=['docker','run','-i','--network','none','--rm','--pull=never','--read-only','--tmpfs','/tmp:rw,size=128m','--cap-drop=ALL','--security-opt=no-new-privileges','--cpus=1','--memory=2g','--pids-limit=128','-w','/root/my_repo','--entrypoint','/opt/miniconda3/envs/testbed/bin/python',image,'-B','-c',Path('surface.py').read_text()]
sp.run(cmd,stdin=open('SG_draft.json'),check=True)
