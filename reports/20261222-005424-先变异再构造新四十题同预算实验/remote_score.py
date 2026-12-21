"""Send only generated suites to the designated evaluation machine."""
import json,subprocess,shlex
from pathlib import Path
from model import save

keyfile=Path('.cache/locked.json')
trials={n:g for n,g in json.loads(keyfile.read_text()).items() if '__' in n}
images=json.loads(Path('sg_catalog.json').read_text())
archive=Path('.cache/versions.jsonl')
done=[]
if archive.exists():
    for line in archive.read_text().splitlines():
        k,v,r=json.loads(line)
        if 'infra' not in r:done.append([k,v])
cmd='unset DOCKER_CONTEXT; cd /root/Baxxhy/work2/benchmarks/SpecGuardBench && export DOCKER_HOST=unix:///run/mutate-docker.sock && python3 -c '+shlex.quote(Path('evaluate_sg.py').read_text())
with subprocess.Popen(['ssh','-o','ClearAllForwardings=yes','4x3090',cmd],stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True) as p:
    p.stdin.write(json.dumps([trials,images,done]))
    p.stdin.close()
    with archive.open('a') as f:
        for line in p.stdout:
            k,v,r=json.loads(line)
            print(k,v,r.get('infra','ok'),flush=True)
            f.write(line)
            f.flush()
    if p.wait():raise RuntimeError('remote error')
for k,group in trials.items():
    versions={}
    for line in archive.read_text().splitlines():
        n,v,r=json.loads(line)
        if n==k:versions[v]=r
    if not versions or any('infra' in r for r in versions.values()):
        print('incomplete',k)
        continue
    save(Path('.scores',k+'.json'),{arm:{v:rows[arm] for v,rows in versions.items()} for arm in group})
