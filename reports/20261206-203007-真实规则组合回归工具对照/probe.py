import json,os,subprocess,sys,tempfile
from pathlib import Path
def git_result(paths,patterns=('.*','!**/node_modules/**'),base=None):
    assert isinstance(paths,list) and 1<=len(paths)<=12
    env={**os.environ,'GIT_CONFIG_NOSYSTEM':'1','GIT_CONFIG_GLOBAL':'/dev/null','LC_ALL':'C'}
    rows=[]
    for name in paths:
        path=Path(name)
        assert not path.is_absolute() and path.parts and len(name)<=240
        assert not {'..','.git','.gitignore'}.intersection(path.parts) and '\n' not in name and '\0' not in name
        with tempfile.TemporaryDirectory(dir=base) as t:
            w=Path(t)
            subprocess.run(['git','init','-q'],env=env,cwd=w,check=True,timeout=5)
            file=w/path
            file.parent.mkdir(parents=True,exist_ok=True)
            file.touch()
            (w/'.gitignore').write_text('\n'.join(patterns)+'\n')
            r=subprocess.run(['git','-c','core.excludesFile=/dev/null','check-ignore','-q','--',name],cwd=w,env=env,timeout=5)
            assert r.returncode in (0,1)
            rows.append({'path':name,'ignored':r.returncode==0})
    return rows
if __name__=='__main__':
    print(json.dumps(git_result(json.loads(sys.argv[1]),base=Path(__file__).resolve().parent)))
