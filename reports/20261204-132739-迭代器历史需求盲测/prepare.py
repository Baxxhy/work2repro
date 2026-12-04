import ast,inspect,json,subprocess,sys,tarfile,io
from pathlib import Path
p=Path(__file__).resolve().parent
repo=Path(sys.argv[1]);root=Path(sys.argv[2])
def git(*args):
    return subprocess.check_output(['git','-C',str(repo),*args])
tasks=json.loads((p/'selection.json').read_text())
for task in tasks:
    for side,ref in [('before',task['fix']+'^'),('after',task['fix'])]:
        origin=git('rev-parse',ref).decode().strip()
        target=root/task['name']/side;target.mkdir(parents=True,exist_ok=True)
        with tarfile.open(fileobj=io.BytesIO(git('archive',origin))) as tar:tar.extractall(target,filter='data')
        task[side]=origin
    api=next(node for node in ast.parse((root/task['name']/'before/more_itertools/more.py').read_text()).body if getattr(node,'name','')==task['name'])
    task['doc']=ast.get_docstring(api)
(p/'tasks.json').write_text(json.dumps(tasks,indent=2))
