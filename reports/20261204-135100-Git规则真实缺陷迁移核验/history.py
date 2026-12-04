import subprocess,sys,io,tarfile,shutil,tempfile,os,json
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
p=Path(__file__).resolve().parent
repo=Path(sys.argv[1]);root=Path(sys.argv[2])
def target(tag,side):return root/tag/side
commits={}
for tag in ['f404ca4','1f65b8d']:
    commits[tag]={}
    for side,rev in [('before',tag+'^1'),('after',tag)]:
        sha=subprocess.check_output(['git','-C',str(repo),'rev-parse',rev],text=True).strip()
        dest=target(tag,side);dest.mkdir(parents=True,exist_ok=True)
        with tarfile.open(fileobj=io.BytesIO(subprocess.check_output(['git','-C',str(repo),'archive',sha]))) as t:t.extractall(dest,filter='data')
        commits[tag][side]=sha
def run(job):
    tag,prod,test=job
    with tempfile.TemporaryDirectory() as t:
        w=Path(t);shutil.copytree(target(tag,test)/'tests',w/'tests')
        env=dict(os.environ,PYTHONPATH=str(target(tag,prod)),PYTEST_DISABLE_PLUGIN_AUTOLOAD='1',PYTHONDONTWRITEBYTECODE='1')
        origin=subprocess.check_output([sys.executable,'-c','import pathspec;print(pathspec.__file__)'],cwd=w,env=env,text=True)
        assert str(target(tag,prod)) in origin
        r=subprocess.run([sys.executable,'-m','pytest','--tb=line','-q','-c','/dev/null','tests/test_06_gitignore.py'],cwd=w,env=env,text=True,capture_output=True,timeout=90)
        assert r.returncode in (0,1),r.stdout[-1900:]+r.stderr[-500:]
        return dict(tag=tag,prod=prod,test=test,summary=r.stdout.splitlines()[-1],failed=[l for l in r.stdout.splitlines() if l.startswith('FAILED ')])
with ThreadPoolExecutor(4) as pool:rs=list(pool.map(run,[(t,v,s) for t in commits for v in ['before','after'] for s in ['before','after']]))
(p/'history.json').write_text(json.dumps(dict(commits=commits,runs=rs),indent=2))
print(*rs,sep='\n')
