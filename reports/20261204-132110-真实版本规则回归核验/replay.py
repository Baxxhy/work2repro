from pathlib import Path
import sys,subprocess,shutil,os,tempfile,json,re
from concurrent.futures import ThreadPoolExecutor
p=Path(__file__).resolve().parent
source=Path(sys.argv[1])
pairs=[(493,'5984e3b','e99b37e'),(561,'3223f8c','cb21fc7'),(712,'cc0c65c','c52d2b3')]
def resolve(short):
    return next(source.glob('packaging-'+short+'*'))
def run(job):
    number,tests,product=job
    target=resolve(product)
    lib=target/'src' if (target/'src/packaging').is_dir() else target
    with tempfile.TemporaryDirectory() as temp:
        root=Path(temp)
        shutil.copytree(resolve(tests)/'tests',root/'tests')
        env=dict(os.environ,PYTHONPATH=os.pathsep.join([str(lib),os.environ.get("HIST_TEST_DEPS","")]),PYTEST_DISABLE_PLUGIN_AUTOLOAD='1',PYTHONDONTWRITEBYTECODE='1',PYTHONHASHSEED='123')
        origin=subprocess.check_output([sys.executable,'-c','import packaging; print(packaging.__file__)'],cwd=root,env=env,text=True).strip()
        assert str(lib) in origin,origin
        r=subprocess.run([sys.executable,'-m','pytest','-q','--tb=line','--disable-warnings','-c','/dev/null','tests/test_specifiers.py'],cwd=root,env=env,capture_output=True,text=True,timeout=240)
        lines=r.stdout.splitlines()
        if not lines or r.returncode not in (0,1):raise ValueError((number,tests,product,r.stderr[-400:],lines[-12:]))
        return dict(pr=number,tests=resolve(tests).name,product=target.name,summary=lines[-1],failed=[l for l in lines if l.startswith('FAILED ')],exit=r.returncode)
jobs=[(n,t,x) for n,a,b in pairs for t in (a,b) for x in (a,b)]
with ThreadPoolExecutor(4) as ex: results=list(ex.map(run,jobs))
(p/'history.json').write_text(json.dumps(results,indent=2))
for r in results:print(r['pr'],r['tests'][10:17],r['product'][10:17],r['summary'],r['failed'][:6])
