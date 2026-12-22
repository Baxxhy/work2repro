import docker,subprocess,os,inspect,concurrent.futures,re
import runtime_env
from mutation_pipeline import docker_runner as dr
assert os.environ['DOCKER_HOST']=='unix:///run/mutate-docker.sock'
assert subprocess.check_output(['docker','info','--format','{{.DockerRootDir}}'],text=True).strip()=='/root/lby-docker'
runtime_env.enable()
source=inspect.getsource(dr)
assert 'cp -r /root/my_repo/* /testbed/' in source
images=open('images').read().split()
assert len(set(images))==len(images)==13
def test(img):
    name=img.split('specs_')[1].split('-instance')[0]
    module={'scikit_learn':'sklearn'}.get(name,name)
    client=docker.from_env(timeout=300)
    c=client.containers.run(img,entrypoint='sleep',command=['infinity'],detach=True,network_mode='none')
    try:
        cmd="""source /opt/miniconda3/etc/profile.d/conda.sh && conda activate testbed && cd /testbed && rg --version | head -1 && rg --files | head -1 && """
        if module in ('pandas','sklearn','matplotlib','astropy'):
            cmd+='rm -rf /testbed/* && cp -r /root/my_repo/* /testbed/ && '
            cmd+='(for b in build/cp*; do if test -f "$b/build.ninja"; then ninja -C "$b" -n -d explain 2>/tmp/why | tail -3; head -2 /tmp/why; fi; done) && '
            cmd+=f"""python -c 'import {module} as m; print(m.__file__)' && """
        cmd+='test "$(command -v rg)" = /usr/local/bin/rg && rg --version >/dev/null'
        rc,out=dr.exec_run_with_timeout(c,cmd,timeout=600)
        print(name,rc,str(out)[-650:],flush=True)
        return rc==0
    finally:
        c.remove(force=True)
        client.close()
with concurrent.futures.ThreadPoolExecutor(4) as pool:
    results=list(pool.map(test,images))
print('passed',sum(results),len(results))
assert all(results)
