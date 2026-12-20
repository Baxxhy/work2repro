from engine4 import ROOT, P, save, evaluate, json, shutil, cf
import hashlib
root=P('lite517/taskiq')
plugin=root/'plugin'
plugin.mkdir(parents=True,exist_ok=True)
shutil.copyfile(P(__file__).with_name('taskiq_compat.py'),plugin/'taskiq_compat.py')
def job(k):
    d=root/k
    d.mkdir(exist_ok=True)
    origin=P('fix4/cause59')/k
    mounts=json.loads((origin/'mounts.json').read_text())
    assert all(m.startswith('/root/lby-docker/tex-repair/') and P(m).is_dir() for m in mounts)
    save(d/'mounts.json', mounts+[str(plugin.resolve())])
    save(d/'settings.json',dict(paths=[],options=['-e','OPENBLAS_NUM_THREADS=1','-e','OMP_NUM_THREADS=1','-e','PYTEST_PLUGINS=taskiq_compat']))
    for f in ['test_generated.py','meta.json']:
        shutil.copyfile(P('out')/k/f,d/f)
    score=evaluate(d)
    raw=(d/'test_generated.py').read_bytes()
    assert raw==(P('out')/k/'test_generated.py').read_bytes()
    assert score['base'].keys()==score['head'].keys() and score['entry']
    save(d/'score.json',score)
    print(k,len(score['head']),hashlib.sha256(raw).hexdigest(),flush=True)
with cf.ThreadPoolExecutor(3) as pool:
    list(pool.map(job,['0456-000','0456-001','0457-000']))
