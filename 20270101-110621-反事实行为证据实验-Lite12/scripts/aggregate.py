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
from eval_pipeline.models import ProofExecResult,BaselineResult,SEMANTIC_FAILURE_KINDS
assert s=='4a454bde108c'
cfg,loader,tasks,runner=h.setup([s],group,'aggregate',arms='BC',jobs=2)
out=D/'score'/group/'outputs'
scores={}
for a in 'BC':
 cfg.output_dir=h.r.output/a
 cfg.output_dir.mkdir(exist_ok=True,parents=True)
 cfg.baselines=[h.r.BaselineConfig(a,h.r.MODEL,'codex',h.r.VERSION)]
 br=BaselineResult.from_dict(read(out/a/'frozen.json')[0])
 sid=row['sid']
 assert sha(br.certificates[sid].code)==read(R/'frozen.json')[s][a]
 paths=out/'unique/proof_results'/(a+'_'+h.r.MODEL)
 selected={}
 for path in sorted(paths.glob('*')):
  if not (path.suffix=='.json' or path.suffix.startswith('.infra')):continue
  item=ProofExecResult.from_dict(read(path))
  assert item.instance_id==row['iid'] and item.spec_id==sid and item.baseline==a
  if a=='B':assert item.error=="build_cases() contains forbidden oracle key 'expected'"
  else:assert item.kind!='infra_error'
  selected.setdefault(path.stem,path)
 assert len(selected)==5
 proofs=[ProofExecResult.from_dict(read(p)) for p in selected.values()]
 save(cfg.output_dir/'inputs.json',[str(p.relative_to(R)) for p in selected.values()])
 diffs=h.r.DifferentialAnalyzer(cfg).analyze(tasks,[br],proofs)
 summary=h.r.MetricsReporter(cfg).compute_and_save(tasks,[br],diffs,proof_results=proofs)
 o=diffs[0].per_spec[sid]
 controls=[p.kind for p in proofs if p.target_state=='control']
 cross=any(k in SEMANTIC_FAILURE_KINDS for k in controls)
 scores[a]=dict(detect=o.missed is False,gold=bool(o.gold_firing),cross=cross,valid=bool(o.valid_cert),faith=bool(o.valid_cert) and not cross,broken=bool(o.cert_broken),missing=not o.has_certificate,gold_kind=o.gold_kind,mutant_kind=o.mutant_kind,controls=controls)
 for k,name in zip(('detect','gold','cross','valid','faith'),('detected','gold_firings','cross_firings','valid','sound')):
  assert int(scores[a][k])==summary['counts'][name],(k,summary['counts'])
 print(a,scores[a])
save(D/'scores.json',scores)
