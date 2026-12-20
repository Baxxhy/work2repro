from jobs import *
from dataclasses import asdict
from blindcourt import *
os.environ.pop('DOCKER_CONTEXT',None)
os.environ['DOCKER_HOST']='unix:///run/mutate-docker.sock'
assert sp.check_output(['docker','info','--format','{{.DockerRootDir}}'],text=True).strip()=='/root/lby-docker'
img='sha256:7b6aaa1e68b6b3e367a3748078e123ed19bd7312208b4dd79e1ca401a95f02e6'
class Kernel:
 def filter_and_certify(self,spec,raw):
  code=json.dumps([asdict(spec),asdict(raw)])
  f=folder(spec.task_id)/('partition-'+sha(code)[:12]+'.json')
  if not f.exists():
   z3dir=(D/'.venv/lib/python3.13/site-packages/z3').resolve()
   cmd=['docker','run','-i','--pull=never','--rm','--network','none','--cpus','1','--memory','768m','--pids-limit','32','--cap-drop=ALL','--security-opt','no-new-privileges','--user','65534:65534','--read-only','-v',str(D/'.engine/blindcourt')+':/opt/engine/blindcourt:ro','-v',str(z3dir)+':/opt/engine/z3:ro','-w','/opt/engine',img,'python','-B','-c',P('kernel.py').read_text()]
   v=json.loads(sp.check_output(cmd,input=code,text=True,timeout=150))
   dump(f,v)
  v=read(f)
  for key,cls in [('must_hold',MustHoldClause),('free_dof',FreeDOF),('undefined_domains',UndefinedDomain),('y_plus_witnesses',WitnessCase),('y_minus_witnesses',WitnessCase),('rejected_witnesses',WitnessCase)]:v[key]=[cls(**r) for r in v[key]]
  return EpistemicPartition(**v)
def prepare(k):
 b=Model(k);s=get_spec(k);raw=b.build_blind_epistemic_partition(s)
 p=Kernel().filter_and_certify(s,raw)
 b.stage='author'
 if isSG(k):
  c=read('sgdraft.json')[k]
 else:c=b.author_causal_tests(s,p)
 dump(folder(k)/'draft.json',dict(code=c))
 log(k,'draft',len(c))
if __name__=='__main__':
 with cf.ThreadPoolExecutor(6) as pool:list(pool.map(prepare,pilot))
