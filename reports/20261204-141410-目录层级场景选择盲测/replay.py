"""Compare each four-case suite with Git and two isolated historical packages."""
import csv
import io
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tarfile
from tempfile import TemporaryDirectory

repo = Path(sys.argv[1]).resolve()
ref = "45fe1e5"
root = Path(__file__).resolve().parent
runner = """
import json, sys
from pathspec import GitIgnoreSpec
spec = GitIgnoreSpec.from_lines(['assets/***/'], backend='simple')
print(json.dumps([bool(spec.match_file(p)) for p in json.load(sys.stdin)]))
"""
def product(snapshot, paths):
    env = dict(os.environ, PYTHONPATH=str(snapshot), PYTHONDONTWRITEBYTECODE='1')
    result = subprocess.check_output([sys.executable, '-c', runner], input=json.dumps(paths), text=True, cwd=snapshot, env=env)
    return json.loads(result)

with TemporaryDirectory() as temp:
    work = Path(temp)
    for side,revision in [('before',ref+'^1'),('after',ref)]:
        blob = subprocess.check_output(['git','-C',repo,'archive',revision,'pathspec'])
        with tarfile.open(fileobj=io.BytesIO(blob)) as archive:
            archive.extractall(work/side,filter='data')
    writer = csv.writer(sys.stdout,lineterminator='\n')
    writer.writerow(['suite','group','path','expected','git','before','after','coexist'])
    for index in range(1,7):
        rows = json.loads((root/f'pred-{index:02}.json').read_text())['cases']
        paths = [row['path'] for row in rows]
        assert len(rows)==len(set(paths))==4
        coexist = not any(b.startswith(a+'/') for a in paths for b in paths)
        env = dict(os.environ, GIT_CONFIG_NOSYSTEM='1',GIT_CONFIG_GLOBAL='/dev/null',HOME=str(work),XDG_CONFIG_HOME=str(work))
        def git(*args,check=True):
            return subprocess.run(['git','-c','core.excludesFile=/dev/null',*args],cwd=sandbox,env=env,capture_output=True,check=check)
        before,after = [product(work/s,paths) for s in ('before','after')]
        for j,(row,b,a) in enumerate(zip(rows,before,after,strict=True)):
            path=row['path']
            sandbox=work/f'git-{index}-{j if not coexist else 0}'
            if not sandbox.exists():
                sandbox.mkdir()
                git('init','-q','--template=')
                (sandbox/'.gitignore').write_text('assets/***/\n')
            assert all(re.fullmatch(r'[a-zA-Z0-9_.-]+',c) and c not in ('.','..','.git','.gitignore') for c in path.split('/'))
            p = sandbox/path
            p.parent.mkdir(parents=True,exist_ok=True)
            p.touch(exist_ok=False)
            code = git('check-ignore','-q','--',path,check=False).returncode
            assert code in (0,1) and type(row['ignored']) is bool
            writer.writerow([index,'open' if index%2 else 'guided',path,row['ignored'],code==0,b,a,coexist])
