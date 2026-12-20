"""Run from TestExplora root with PYTHONPATH=.:repair:fix2:fix3:fix4. Raw logs stay local."""
from engine4 import *
import hashlib
from pathlib import Path
audit=Path(__file__).resolve().parent
dest=ROOT/'fix4'/'cause59'
def load(p):return json.loads(P(p).read_text())
o=load('fix4/live/outcomes.json')['tasks']
r=load('fix4/live/all-retries.json')
selected=sorted(k for k,v in r['tasks'].items() if v['state']=='unpaired' and not v.get('later_retry') and k not in r['external_fixture_diagnostics'] and o[k]['state']=='modified_only')
assert len(selected)==46
def job(k):
    d=dest/k
    if (d/'audit.json').exists():
        if 'PackageNotFoundError' not in (d/'audit.json').read_text():return
        d=dest/'metadata'/k
        if (d/'audit.json').exists():return
    d.mkdir(parents=True,exist_ok=True)
    raw=(P('out')/k/'test_generated.py').read_bytes()
    assert any(raw in a.read_bytes() for a in (P('out')/k).glob('answer*.txt'))
    summary=dict(task=k,test_sha=hashlib.sha256(raw).hexdigest())
    try:compile(raw,'test_generated.py','exec')
    except SyntaxError as exc:
        summary['syntax_line']=exc.lineno
        save(d/'audit.json',summary)
        return
    var=P(o[k]['variants'][0]['path']).parent
    env,=[f.parent for f in var.rglob('score.json') if (f.parent/'mounts.json').exists() and f.parent.name==k]
    for name in ('settings.json','mounts.json','compile.sh','py310','expat','django','setup_tests'):
        if (env/name).exists():shutil.copyfile(env/name,d/name)
    idx=int(k[:4])
    with tempfile.TemporaryDirectory(dir=ROOT) as tmp:
        src=P(tmp);src.chmod(0o755)
        with tarfile.open(f'archives/{idx}.tar.gz') as tar:
            for f in tar:
                if not f.isfile() or f.size>64000000:continue
                f.name=f.name.partition('/')[2]
                if f.name and '.git' not in P(f.name).parts:tar.extract(f,src,filter='data')
        (src/'_tex_test.py').write_bytes(raw)
        shutil.copyfile('report.py',src/'_tex_result.py')
        if d.parent.name=='metadata':
            import tomllib
            if (src/'pyproject.toml').exists():
                info=tomllib.loads((src/'pyproject.toml').read_text())
                info=info.get('project') or info['tool']['poetry']
            else:
                tree=ast.parse((src/'setup.py').read_text())
                info={v.arg:v.value.value for v in ast.walk(tree) if isinstance(v,ast.keyword) and isinstance(v.value,ast.Constant)}
            name,version=info['name'],info['version']
            assert re.fullmatch(r'[A-Za-z0-9_.-]+',name) and re.fullmatch(r'[A-Za-z0-9_.+-]+',version)
            md=src/(name.replace('-','_')+'-'+version+'.dist-info')
            md.mkdir(exist_ok=True)
            (md/'METADATA').write_text(f'Metadata-Version: 2.1\nName: {name}\nVersion: {version}\n')
        for side in ('base','head'):
            if side=='head':sp.run(['git','apply','--whitespace=nowarn','-'],cwd=src,input=rows[idx]['code_patch'].encode(),check=True,capture_output=True)
            assert (src/'_tex_test.py').read_bytes()==raw
            try:
                result=execute(d,src,side)
                summary[side]=dict(cases=len(result['cases']),passed=list(result['cases'].values()).count('pass'))
            except ValueError:
                logs=(d/(side+'.log')).read_text(errors='replace')
                error=[z for z in logs.splitlines() if z.startswith('E ') or 'reserved name' in z]
                summary[side]=dict(cases=0,error=(error or logs.splitlines())[-1][:170])
    save(d/'audit.json',summary)
    print(k,summary['base']['cases'],summary['head']['cases'],flush=True)
if __name__=='__main__':
    if '--metadata' in sys.argv:selected=[k for k in selected if (dest/k/'audit.json').exists() and 'PackageNotFoundError' in (dest/k/'audit.json').read_text()]
    with cf.ThreadPoolExecutor(5) as pool:
        handles={pool.submit(job,k):k for k in selected}
        for f in cf.as_completed(handles):
            try:f.result()
            except Exception:print(handles[f],traceback.format_exc(),flush=True)
