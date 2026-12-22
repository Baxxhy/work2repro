"""Run on the benchmark host as trusted preparation only; agents cannot see this process."""
import json,os,subprocess,sys,concurrent.futures as cf
from pathlib import Path
def docker(*args,stdin=''):
    return subprocess.check_output(['docker',*args],input=stdin,text=True,stderr=subprocess.PIPE).strip()
assert docker('info','--format','{{.DockerRootDir}}')=='/root/lby-docker'
tasks=json.load(open(".private/input.json"));catalog=json.load(open("sg_catalog.json"));excluded=json.load(open("exclusions.json"))
rows={}
for l in open(os.environ['G']+'/data/full_set.jsonl'):
    r=json.loads(l);key=r['instance_id']+'_'+r['spec']['spec_id']
    if key in tasks:
        assert r['spec']['text']==tasks[key]['text']
        rows[key]=(r['mask_patch'],r['gold_patch'])
assert len(rows)==20
clean=r"""
import os,subprocess,sys,shutil,json
from pathlib import Path
first,second,excluded=json.load(sys.stdin)
roots=set()
for name in ['/root/my_repo','/testbed']:
 p=Path(name).resolve()
 if p.joinpath('.git').exists():
    sha=subprocess.check_output(['git','rev-parse','HEAD'],cwd=p,text=True).strip()
    assert sha.startswith(sys.argv[1]), (name,sha)
    roots.add(p)
assert roots
for root in roots:
 for patch in (first,second):
    if patch.strip():subprocess.run(['git','apply','--whitespace=nowarn','-'],input=patch,text=True,cwd=root,check=True)
 for n in excluded:
    assert not n.startswith('/') and '..' not in Path(n).parts
    dest=root/n
    if dest.is_file():dest.unlink()
 for p in [root/'.git',root/'.pytest_cache',root/'.mypy_cache',root/'.ruff_cache']:
    if p.is_dir():shutil.rmtree(p)
    elif p.exists():p.unlink()
 for p in root.rglob('*.pyc'):p.unlink(missing_ok=True)
 for p in root.rglob('.git'):
    if p.is_dir():shutil.rmtree(p)
    elif p.exists():p.unlink()
for p in ['/root/.cache','/root/.bash_history','/root/.gitconfig','/root/.ssh','/root/.netrc','/root/.config','/root/.local/share/Trash']:
 if os.path.isdir(p):shutil.rmtree(p)
 elif os.path.isfile(p):os.remove(p)
os.chmod('/root',0o711)
print(json.dumps([str(sorted(roots)[0]),sha,sys.executable]))
"""
def job(pair):
 k,patch=pair;repo=k.split('__')[1].split('.')[0].replace('-','_')
 image='libercoders/featurebench-specs_'+repo+'-instance_'+catalog[repo]
 tag='deepbase-170310:'+str(list(tasks).index(k))
 cid=docker('run','--rm','-d','--network=none','--pull=never','--user=0','--entrypoint','sleep',image,'900')
 try:
    meta=json.loads(docker('exec','-i',cid,'bash','-lc','python -B -c "$1" "$2"','_',clean,k.split('.')[1],stdin=json.dumps([*patch,excluded[k]])).splitlines()[-1])
    digest=docker('commit',cid,tag)
    root,rev,py=meta
    check=docker('run','--rm','--network=none','--user=65534:65534','--read-only','--tmpfs','/tmp','-w',root,'--entrypoint',py,tag,'-c','import os;assert not os.path.exists(".git");print(os.getcwd())')
    print(json.dumps([k,dict(image=digest,root=root,commit=rev,python=py,source=docker('image','inspect',image,'--format','{{.Id}}'))]),flush=True)
 except subprocess.CalledProcessError as e:print(k,e.stderr[-360:],file=sys.stderr)
 finally:docker('rm','-f',cid)
with cf.ThreadPoolExecutor(5) as ex:list(ex.map(job,rows.items()))
