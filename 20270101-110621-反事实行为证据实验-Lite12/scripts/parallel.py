import os,json,hashlib,sys,types,time,traceback,ast
from pathlib import Path
R=Path(__file__).resolve().parent
W=Path('/root/Baxxhy/work2v2/specduel_lite/native_luna_1230/worker')
phase,s=sys.argv[1:]
D=R/'slots'/s
A=(D/'A.py').read_text()
def read(p):return json.loads(p.read_bytes())
def save(p,x):p.write_text(json.dumps(x,ensure_ascii=False,indent=2))
def sha(x):return hashlib.sha256(x.encode()).hexdigest()
sys.path.insert(0,str(W))
import harness as h,ram,docker
def offline(*a,**kw):raise RuntimeError('no pull')
docker.api.client.APIClient.pull=docker.models.images.ImageCollection.pull=offline
h.HERE=D
row=h.dispatch[s]
img,iid=read(W/'images.json')[row['iid']]
worker=types.ModuleType('worker')
worker.mount=ram.mount
worker.BASE=worker.ROOT=W
worker.read=read
sys.modules['worker']=worker
import prebuilt
prebuilt.install('eval')
worker.mount(img,iid,R/'dotfiles','cf12-'+phase+'-'+s)
sys.path.insert(0,str(W/'native'))
os.environ['PATH']=str(Path(read(W/'machine.json')['cli']).parent)+':'+os.environ['PATH']
from transport import Session,schema
def run(code,candidate=''):
 script='draft='+repr(code)+'\ncandidate='+repr(candidate)+'\n'+(R/'probe.py').read_text()
 put(script,'/tmp/cf.py')
 rc,b=c.exec_run(['timeout','-k','3','240',h.PYTHON,'-B','/tmp/cf.py'],workdir='/testbed',environment=h.ENV)
 t=b.decode(errors='replace')
 if rc or 'CFRESULT' not in t:return {'error':t[-1000:],'rc':rc,'rows':[]}
 return json.loads(t.rsplit('CFRESULT',1)[1].splitlines()[0])
def visible(work,prompt,container,write,arms):
 global c,put
 c,put=container,write
 assert c.image.id==iid and row['requirement'] in prompt and c.attrs['HostConfig']['NetworkMode']=='none'
 assert sha(prompt)==read(W/'machine.json')['prompts'][s]
 base=run(A)
 save(D/(phase+'.json'),base)
 assert base['rows'] and any(z['calls'] for z in base['rows']) and not any(z['status']=='error' for z in base['rows']),str(base)[-500:]
 if phase=='online':
  import revise
  assert not (D/'input.json').exists()
  revise.go(D,run,base,A,row['requirement'],Session,schema,save)
 (work/'A').mkdir(exist_ok=True)
 h.r.dump(work/'A/done.json',dict(code=A))
 return A
group=row['name'][0]
code=(D/'C.py').read_text()
assert sha(code)==read(R/'frozen.json')[s]['C']
out=D/'score'/group/'outputs'
assert read(out/'C/frozen.json')[0]['certificates'][row['sid']]['code']==code
cfg,loader,tasks,runner=h.setup([s],group,'parallel',arms='C',jobs=1)
cfg.output_dir=out/'unique'
assert cfg.skip_existing and cfg.container_isolation=='arm'
if not (D/'scores.json').exists() and not list((cfg.output_dir/'proof_results').glob('C*/*.json')):
 br=h.r.result(row['iid'],row['sid'],'C',code)
 results=h.r.ProofExecutor(cfg,runner).run_all(tasks,[br])
 print('finished',s,len(results))
else:print('already active',s)
