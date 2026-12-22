"""Uniform TestExplora infrastructure replay. Only dependencies, packaging metadata and scratch cwd change."""
import ast,concurrent.futures,os,json,re,tempfile,subprocess
from pathlib import Path
import evaluate_te as te
from plan import read
from model import save

def mounts(b,k,existing):
    lists=[]
    for phase in ('fix4','fix3','fix2'):
        root=b/phase/'out'/k
        for p in sorted(root.glob('**/'+k+'/mounts.json')):
            lists.append(read(p))
    # Longest dependency manifest, then any original paths. No benchmark scores.
    candidates=max([existing]+lists,key=len)
    return list(dict.fromkeys(d for d in candidates+existing if Path(d).is_dir() and
                    Path(d).resolve().is_relative_to('/root/lby-docker')))

def install_metadata(repo):
    """Recover declared distribution metadata without executing setup.py on the host."""
    path=repo/'setup.py'
    if not path.is_file():return None
    try:
        tree=ast.parse(path.read_text())
        call=next(n for n in ast.walk(tree) if isinstance(n,ast.Call) and ast.unparse(n.func).endswith('setup'))
        attrs={a.arg:a.value.value for a in call.keywords if isinstance(a.value,ast.Constant)}
        name=attrs['name']
        if not re.fullmatch(r'[a-zA-Z0-9._-]+',name):return None
        version=attrs.get('version')
        if not version:
            init=repo/name.replace('-','_')/'__init__.py'
            tree=ast.parse(init.read_text())
            version=next(n.value.value for n in tree.body if isinstance(n,ast.Assign) and
                         ast.unparse(n.targets[0])=='__version__' and isinstance(n.value,ast.Constant))
        if not re.fullmatch(r'[a-zA-Z0-9._+-]+',version):return None
        meta=repo/(name.replace('-','_')+'-'+version+'.dist-info')
        if not meta.exists():
            meta.mkdir()
            (meta/'METADATA').write_text(f'Metadata-Version: 2.1\nName: {name}\nVersion: {version}\n')
        return name,version
    except (ValueError,SyntaxError,OSError,TypeError,KeyError,StopIteration):
        return None

def score(k):
    out=Path('.cache/restored',k+'.json')
    if out.exists():return
    result={a:{} for a in tests[k]}
    with tempfile.TemporaryDirectory(dir=Path('.cache').absolute()) as td:
        for ver,repo in te.commands(k,Path(td)):
            if ver=='base':metadata=install_metadata(repo)
            known={}
            for a,code in tests[k].items():
                if code not in known:known[code]=te.run(repo,code,paths[k])
                result[a][ver]=known[code]
    save(out,result)
    print(k,metadata,'complete',flush=True)

if __name__=='__main__':
    assert os.environ['DOCKER_HOST']=='unix:///run/mutate-docker.sock'
    assert subprocess.check_output(['docker','info','--format','{{.DockerRootDir}}'],text=True).strip()=='/root/lby-docker'
    Path('.cache/restored').mkdir(exist_ok=True,parents=True)
    te.B=Path(os.environ['B'])
    te.dataset=read(te.B/'data.json')
    te.CONTAINER=te.CONTAINER.replace('class Recorder:',"os.chdir('/tmp')\nclass Recorder:")
    tests=read('冻结测试-12-22.json')
    paths={k:mounts(te.B,k,v) for k,v in read('mounts.json').items()}
    save('恢复依赖-12-22.json',paths)
    with concurrent.futures.ThreadPoolExecutor(6) as pool:list(pool.map(score,paths))
