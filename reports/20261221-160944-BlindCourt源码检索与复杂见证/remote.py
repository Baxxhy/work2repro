"""Only on SG worker. Expose masked sources for exploration, separate scoring."""
from sgbase import *
item=json.load(sys.stdin)
k=item['key']; i=k.rsplit('_',1)[0]
rows=[v for v in map(json.loads,open('../data/full_set.jsonl')) if v['instance_id']==i]
row=next(v for v in rows if v['spec']['spec_id']==k.rsplit('_',1)[1])
mode=item['operation']
assert mode in {'context','probe','score','explore'}
info=dict(hatch=k.startswith('pypa__'),mode=mode,mapping=row['spec']['code_mapping'],packet=item,child=P('native.py').read_text())
if mode=='score':
    info.update(start=[row['mask_patch'],row['gold_patch']],versions={'gold':'',**{v['spec']['spec_id']:v['mutant_patch'] for v in rows}})
else:
    info.update(start=[],versions={'masked':''})
mask=P('../native-full291-20261214-130824/mask_view.py').read_text()
wrapper=init+'\nfrom pathlib import Path\n'+mask+r"""
import os,tempfile,shutil
src=Path('/testbed' if d['hatch'] else '/root/my_repo')
assert sp.check_output(['git','rev-parse','HEAD'],cwd=src,text=True).strip().startswith(d['commit'])
root=Path(tempfile.mkdtemp())
os.chdir(root)
p=sp.Popen(['git','-C',str(src),'archive','HEAD'],stdout=sp.PIPE)
sp.run(['tar','-xf','-'],stdin=p.stdout,check=True)
assert p.wait()==0
if d['mode']!='score':
    maps=[dict(m,file=m['file'].removeprefix('/testbed/').removeprefix('/root/my_repo/')) for m in d['mapping']]
    masked=mask(root,dict(code_mapping=maps))
    if d['mode']=='context':
        out={}
        for m in maps:
            if m['function']=='module-level import':continue
            lines=(root/m['file']).read_text().splitlines()
            x=int(str(m['lines']).split('-')[0])
            import re
            outer=[l for l in lines[:x] if re.match(r'^class ',l)]
            out[m['file']+':'+m['function']]=('Enclosing class candidate: '+str(outer[-1:])+'\n'+'\n'.join(lines[max(0,x-22):x+40]))[:4000]
        print(json.dumps(out));sys.exit()
    if d['mode']=='explore':
        q=d['packet']['query']
        path=(root/q).resolve()
        if path.is_file() and root in path.parents:print(json.dumps(path.read_text(errors='ignore')[:10000]))
        else:
            r=sp.run(['grep','-rFn','--include=*.py','--',q[:120],'.'],capture_output=True,text=True)
            print(json.dumps(r.stdout[:8000]))
        sys.exit()
def patch(a,rev=False):
    sp.run(['git','apply','--whitespace=nowarn']+(['-R'] if rev else [])+['-'],input=a,text=True,check=True,capture_output=True)
for a in d['start']:patch(a)
out={}
for name,diff in d['versions'].items():
    if diff:patch(diff)
    env=dict(os.environ,PYTHONPATH=str(root)+':'+str(root/'src'),HOME='/tmp',MPLCONFIGDIR='/tmp/mpl')
    r=sp.run([sys.executable,'-B','-c',d['child']],input=json.dumps(d['packet']),text=True,capture_output=True,timeout=135,env=env)
    if r.returncode:out[name]={'error':r.stderr[-340:]}
    else:out[name]=json.loads(r.stdout.strip().splitlines()[-1])
    if diff:patch(diff,True)
print(json.dumps(out))
"""
print(json.dumps(run(i,info,wrapper)))
