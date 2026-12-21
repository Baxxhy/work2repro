"""Only on SG worker. Expose masked sources for exploration, separate scoring."""
from sgbase import *
item=json.load(sys.stdin)
k=item['key']; i=k.rsplit('_',1)[0]
rows=[v for v in map(json.loads,open('../data/full_set.jsonl')) if v['instance_id']==i]
row=next(v for v in rows if v['spec']['spec_id']==k.rsplit('_',1)[1])
mode=item['operation']
assert mode in {'context','probe','score','explore','import'}
info=dict(projection=P('projection.py').read_text(),importer=P('importer.py').read_text(),mode=mode,mapping=row['spec']['code_mapping'],packet=item,child=P('native.py').read_text())
if mode=='score':
    info.update(start=[row['mask_patch'],row['gold_patch']],versions={'gold':'',**{v['spec']['spec_id']:v['mutant_patch'] for v in rows}})
else:
    info.update(start=[],versions={'masked':''})
mask=P('../native-full291-20261214-130824/mask_view.py').read_text()
wrapper=init+'\nfrom pathlib import Path\n'+mask+r"""
import os,tempfile,shutil
src=next(x for x in (Path('/root/my_repo'),Path('/testbed')) if (x/'.git').exists())
assert sp.check_output(['git','rev-parse','HEAD'],cwd=src,text=True).strip().startswith(d['commit'])
root=Path(tempfile.mkdtemp())
os.chdir(root)
p=sp.Popen(['git','-C',str(src),'archive','HEAD'],stdout=sp.PIPE)
sp.run(['tar','-xf','-'],stdin=p.stdout,check=True)
assert p.wait()==0
# Recover generated artifacts only. Never link a Python source tree back into the overlay.
for base,dirs,files in os.walk(src):
    rel=Path(base).relative_to(src)
    dirs[:]=[x for x in dirs if x not in ('.git','.venv','__pycache__')]
    for name in files:
        path=Path(base)/name
        if not (name.endswith(('.so','.pyd','.dylib')) or '.so.' in name or any(x.endswith(('.dist-info','.egg-info')) for x in rel.parts)):continue
        if not path.is_file() or name.endswith(('.py','.pyc')):continue
        dest=root/rel/name
        dest.parent.mkdir(parents=True,exist_ok=True)
        if not dest.exists():dest.symlink_to(path)
# Prefer the isolated overlay over editable build hooks.
# Meson records final package paths even when the build tree is flat.
for plan in src.glob('build/**/meson-info/intro-install_plan.json'):
    build=plan.parent.parent
    for group in json.loads(plan.read_text()).values():
        for filename,attr in group.items():
            dst=attr.get('destination','').split('/',1)
            if len(dst)!=2 or 'lib' not in dst[0] or not dst[1].endswith(('.so','.pyd','.py')):continue
            path=src/'build'/filename.split('/build/',1)[1] if '/build/' in filename else Path(filename)
            if not path.is_file() or build.resolve() not in path.resolve().parents:continue
            parts=Path(dst[1]).parts
            base=next((p for p in (root,root/'lib',root/'src') if (p/parts[0]/'__init__.py').is_file()),root)
            dest=base/dst[1]
            if root not in dest.resolve().parents or dest.exists():continue
            dest.parent.mkdir(parents=True,exist_ok=True)
            dest.symlink_to(path)
site=root/'sitecustomize.py'
site.write_text("import sys\nsys.meta_path[:]=[h for h in sys.meta_path if 'editable' not in type(h).__module__.lower()]\n")

if d['mode']!='score':
    maps=[dict(m,file=m['file'].removeprefix('/testbed/').removeprefix('/root/my_repo/')) for m in d['mapping']]
    try:
        masked=mask(root,dict(code_mapping=maps))
    except ValueError as e:
        if not str(e).startswith('Missing target'):raise
        # Recreate a pristine overlay before retrying a partially applied mask.
        import ast
        for m in maps:
            f=(root/m['file']).resolve()
            assert root in f.parents
            f.write_bytes((src/m['file']).read_bytes())
        expanded=[]
        for m in maps:
            if m['function']=='module-level import':continue
            tree=ast.parse((root/m['file']).read_text())
            name=m['function'].split('.')[-1]
            groups=[n for n in ast.walk(tree) if isinstance(n,ast.ClassDef) and n.name==name]
            if groups and not any(isinstance(n,(ast.FunctionDef,ast.AsyncFunctionDef)) and n.name==name for n in ast.walk(tree)):
                methods=[n for group in groups for n in group.body if isinstance(n,(ast.FunctionDef,ast.AsyncFunctionDef))]
                if not methods:raise
                expanded.extend(dict(m,function=n.name,lines=str(n.lineno)) for n in methods)
            else:expanded.append(m)
        masked=mask(root,dict(code_mapping=expanded))
    if d['mode'] in ('context','explore'):
        exec(d['projection'])
        print(json.dumps(headers(root,d['packet']['entries'])))
        sys.exit()
    if d['mode']=='import':
        env=dict(os.environ,PYTHONPATH=str(root)+':'+str(root/'src')+':'+str(root/'lib'),HOME='/tmp',MPLCONFIGDIR='/tmp/mpl')
        proc=sp.run([sys.executable,'-B','-c',d['importer']],text=True,capture_output=True,env=env,input=json.dumps(d['packet']))
        print(json.dumps(json.loads(proc.stdout.strip().splitlines()[-1])))
        sys.exit()
def patch(a,rev=False):
    sp.run(['git','apply','--whitespace=nowarn']+(['-R'] if rev else [])+['-'],input=a,text=True,check=True,capture_output=True)
for a in d['start']:patch(a)
def mutations(child,packet):
    rows=[]
    count=1
    while len(rows)<count:
        res=child(dict(packet,mutation=len(rows)))
        rows.append(res)
        if len(rows)==1:
            count=max([0]+[r.get('width',0) for r in res.get('items',{}).values()])
    return rows
out={}
for name,diff in d['versions'].items():
    if diff:patch(diff)
    env=dict(os.environ,PYTHONPATH=str(root)+':'+str(root/'src')+':'+str(root/'lib'),HOME='/tmp',MPLCONFIGDIR='/tmp/mpl')
    def child(packet):
        try:
            r=sp.run([sys.executable,'-B','-c',d['child']],input=json.dumps(dict(packet,sg=True,entries=d['packet']['entries'])),text=True,capture_output=True,timeout=135,env=env)
        except sp.TimeoutExpired:return {'error':'child timeout','items':{},'collection':[['TimeoutExpired','135s']]}
        if r.returncode:return {'error':'child failed'}
        return json.loads(r.stdout.strip().splitlines()[-1])
    if 'batch' in d['packet']:out[name]={key:mutations(child,packet) if key=='mutate' else child(packet) for key,packet in d['packet']['batch'].items()}
    else:out[name]=child(d['packet'])
    if diff:patch(diff,True)
print(json.dumps(out))
"""
print(json.dumps(run(i,info,wrapper)))
