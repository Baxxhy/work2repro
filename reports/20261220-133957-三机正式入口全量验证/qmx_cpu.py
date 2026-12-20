from pathlib import Path
import shutil,json,os,hashlib
base=Path.home()/'Baxxhy/BugReproduce'
mp=base/'bench_preflight/bench_manifest.json'
doc=json.loads(mp.read_text())
assert doc['host']=='qmx' and doc['docker_host']=='unix:///run/user/1006/docker.sock'
name='TDD-Bench-Verified/tddbench/harness/run_evaluation.py'
p=base/name
sha=lambda f:hashlib.sha256(f.read_bytes()).hexdigest()
assert sha(p)==doc['files'][name]
s=p.read_text()
a=s.index('            return client.containers.create(',s.index('def _cached_eval_container'))
b=s.index('    return build_container(',a)
assert s[a:b].count('nano_cpus=')==1
s=s[:a]+'''            options = dict(
                image=test_spec.instance_image_key,
                name=test_spec.get_instance_container_name(run_id), detach=True,
                user="nonroot" if config.get("execute_test_as_nonroot", False) else "root",
                command="tail -f /dev/null", nano_cpus=config.get("nano_cpus"),
                platform=test_spec.platform,
            )
            try:
                return client.containers.create(**options)
            except docker.errors.APIError as err:
                if (options["nano_cpus"] != 2000000000 or test_spec.repo != "pylint-dev/pylint"
                        or err.status_code != 400 or "NanoCPUs can not be set" not in str(err)):
                    raise
                options.pop("nano_cpus")
                container = client.containers.create(**options)
                container._pylint_pair = True
                logger.warning("Rootless Docker lacks CPU quota support. Binding Pylint eval processes to two CPUs.")
                return container
'''+s[b:]
a=s.index('def run_instance(')
s=s[:a]+'''def _eval_process(container, timeout, logger):
    if not getattr(container, "_pylint_pair", False):
        return exec_run_with_timeout(container, "/bin/bash /eval.sh", timeout)
    # Linux affinity applies to this process and is inherited by its subprocesses.
    code = """import os
allowed = sorted(os.sched_getaffinity(0))
offset = int(os.environ.get('HOSTNAME','00')[:2],16) % len(allowed)
pair = {allowed[offset], allowed[(offset+1)%len(allowed)]}
if len(pair)!=2: raise RuntimeError('Two CPUs unavailable')
os.sched_setaffinity(0,pair)
if os.sched_getaffinity(0)!=pair: raise RuntimeError('CPU affinity failed')
with open('/tmp/brt_725_affinity','a') as f: f.write(str(sorted(pair))+chr(10))
os.execv('/bin/bash',['/bin/bash','/eval.sh'])
"""
    result = exec_run_with_timeout(container, ["/opt/miniconda3/envs/testbed/bin/python","-c",code], timeout)
    rc,record = container.exec_run(["cat","/tmp/brt_725_affinity"])
    if rc or not record.strip():
        raise RuntimeError("Pylint eval affinity was not confirmed")
    logger.info("Test CPU affinity %s", record.decode().splitlines()[-1])
    return result


'''+s[a:].replace('exec_run_with_timeout(container, "/bin/bash /eval.sh", timeout)','_eval_process(container, timeout, logger)')
assert s.count('= _eval_process(container, timeout, logger)')==3
compile(s,name,'exec')
def write(p,s):
 b=Path('before_cpu')/p.relative_to(base)
 b.parent.mkdir(exist_ok=True,parents=True)
 if not b.exists():shutil.copy2(p,b)
 t=p.with_suffix('.stage725')
 t.write_text(s)
 shutil.copymode(p,t)
 os.replace(t,p)
write(p,s)
doc['files'][name]=sha(p)
write(mp,json.dumps(doc,sort_keys=True,indent=2))
d=Path('all725_qmx_tdd_r3')
bad=sorted({f.parent.name for f in d.glob('logs/run_evaluation/*/gold_initial/pylint*/run_instance.log') if 'NanoCPUs can not be set' in f.read_text()})
print('Pylint',bad)
assert len(bad)==6
Path('cpu_ids.txt').write_text('\n'.join(bad)+'\n')
