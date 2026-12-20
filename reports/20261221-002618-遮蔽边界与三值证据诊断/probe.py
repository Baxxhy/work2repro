from maskinfo import *
wrapper=init+"""
sp.run(['git','apply','--whitespace=nowarn','-'],input=d.pop('patch'),text=True,check=True)
out={}
for mode in (0,1):
 r=sp.run([sys.executable,'-B','-c',d['child']],input=json.dumps(dict(mode=mode,tasks=d['tasks'])),text=True,capture_output=True,timeout=130)
 if r.returncode:raise RuntimeError(r.stderr[-400:])
 out[mode]=json.loads(r.stdout.split('BOUNDARY=')[-1].splitlines()[0])
print(json.dumps(out))
"""
def probe(pair):
 i,p=pair
 tasks={k:r for k,r in read('suites.json').items() if k.rsplit('_',1)[0]==i}
 x=run(i,dict(tasks=tasks,patch=p,child=P('probe_child.py').read_text()),wrapper)
 return dict(group=i,mask_sha=hashlib.sha256(p.encode()).hexdigest(),results=x)
with cf.ThreadPoolExecutor(3) as e:
 for item in e.map(probe, sorted(masks().items())):print(json.dumps(item),flush=True)
