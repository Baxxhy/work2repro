from pathlib import Path
from docker.models.containers import ContainerCollection
from mutation_pipeline import docker_runner
RG=str(Path(__file__).resolve().parent/'bin/rg')
def enable():
    run=ContainerCollection.run
    execute=docker_runner.exec_run_with_timeout
    def mounted(self,image,*args,**kwargs):
        kwargs.setdefault('volumes',{})[RG]={'bind':'/usr/local/bin/rg','mode':'ro'}
        return run(self,image,*args,**kwargs)
    def restore(container,cmd,*args,**kwargs):
        if isinstance(cmd,str):
            cmd=cmd.replace("rm -rf /testbed/* && cp -r /root/my_repo/* /testbed/",
                            "python -c "+shlex.quote(SYNC))
        return execute(container,cmd,*args,**kwargs)
    ContainerCollection.run=mounted
    docker_runner.exec_run_with_timeout=restore
import shlex
SYNC = """
import os,shutil,stat
from pathlib import Path
def same(a,b):
    if a.stat().st_size != b.stat().st_size: return False
    with a.open('rb') as f,b.open('rb') as g:
        while True:
            x=f.read(1048576)
            if x!=g.read(1048576):return False
            if not x:return True
def remove(p):
    if p.is_symlink() or not p.is_dir():p.unlink()
    else:shutil.rmtree(p)
def sync(src,dst,root=False):
    for b in dst.iterdir():
        if root and b.name.startswith('.'):continue
        if not os.path.lexists(str(src/b.name)):remove(b)
    for a in src.iterdir():
        if root and a.name.startswith('.'):continue
        b=dst/a.name
        if os.path.lexists(str(b)):
            if a.is_symlink() and b.is_symlink() and os.readlink(a)==os.readlink(b):continue
            if not a.is_symlink() and not b.is_symlink():
                if a.is_dir() and b.is_dir():
                    sync(a,b)
                    continue
                if a.is_file() and b.is_file() and same(a,b):
                    if a.stat().st_mode!=b.stat().st_mode:b.chmod(stat.S_IMODE(a.stat().st_mode))
                    continue
            remove(b)
        if a.is_symlink():b.symlink_to(os.readlink(a))
        elif a.is_dir():shutil.copytree(a,b,symlinks=True)
        else:shutil.copy2(a,b)
sync(Path('/root/my_repo'),Path('/testbed'),True)
"""
