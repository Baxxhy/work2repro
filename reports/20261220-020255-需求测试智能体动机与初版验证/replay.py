from pathlib import Path
import csv,json,os,subprocess,sys
os.environ.pop('DOCKER_CONTEXT',None)
os.environ['DOCKER_HOST']='unix:///run/mutate-docker.sock'
assert subprocess.check_output(['docker','info','--format','{{.DockerRootDir}}'],text=True).strip()=='/root/lby-docker'
image='sha256:6d4e96aa005ff35925cd2d374fa12c71cd025d789b3b298b903107b08325f307'
sel=[tuple(l.split()) for l in open('../reqformal-1220-020255-formal/four.tsv')]
inside="""import json,sys,subprocess,unittest,io,types
data=json.load(sys.stdin)
assert subprocess.check_output(['git','rev-parse','HEAD'],text=True).strip()=='e1dcaf9e68fc89731b45235e53245447edf35084'
for patch in data['patches']:
 subprocess.run(['git','apply','-'],input=patch,text=True,check=True)
import pydantic
assert pydantic.__file__.startswith('/root/my_repo/')
for arm,src in data['suites'].items():
 mod=types.ModuleType('tests_'+arm)
 exec(compile(src,arm,'exec'),mod.__dict__)
 t=mod.RequirementTests
 suite=unittest.TestSuite(t(k) for k in dir(t) if k.startswith('test_'+data['sid']+'_'))
 r=unittest.TextTestRunner(stream=io.StringIO()).run(suite)
 assert r.testsRun==5
 print(json.dumps([arm,r.testsRun,len(r.failures),len(r.errors),[x._testMethodName for x,_ in r.failures+r.errors],[y.splitlines()[-1][:120] for _,y in r.failures+r.errors]]))
"""
w=csv.writer(sys.stdout,lineterminator='\n')
w.writerow(['id','version','arm','n','fail','error','cases','reason'])
for line in open('../data/full_set.jsonl'):
 r=json.loads(line);sid=r['spec']['spec_id']
 if (r['instance_id'],sid) not in sel or sid not in ['S17','S19']:continue
 for state in ('gold','mutant'):
  data={'sid':sid,'patches':[r['mask_patch'],r['gold_patch']]+([r['mutant_patch']] if state=='mutant' else []),'suites':{a:Path('suite_'+a+'.py').read_text() for a in ('initial','review','formal')}}
  out=subprocess.check_output(['docker','run','--rm','--pull=never','--network','none','-i','-w','/root/my_repo','--entrypoint','/opt/miniconda3/envs/testbed/bin/python',image,'-B','-c',inside],input=json.dumps(data),text=True)
  for s in out.splitlines():w.writerow([sid,state,*json.loads(s)])
  sys.stdout.flush()
