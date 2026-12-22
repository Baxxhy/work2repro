from pathlib import Path
import subprocess,sys,json,hashlib,concurrent.futures as cf,os
keys=Path('sample.txt').read_text().split()
cfg=json.load(open('experiment_config.json'))
jobs=[('B'+str((i+j)%3),k) for i,k in enumerate(keys) for j in range(3)]
def run(job):
 a,k=job;p=Path('.runs',a,k)
 if (p/'done.json').exists():return
 subprocess.run(['python','-u','deepagents_base/main.py',a,k],check=True)
 assert (p/'done.json').exists()
def grade(a):subprocess.run(['python','-u','deepagents_base/grade.py',a],check=True)
if __name__=='__main__':
 subprocess.run(['sha256sum','--quiet','-c','freeze.sha256'],check=True)
 with cf.ThreadPoolExecutor(cfg['workers']) as pool:
  fs=[pool.submit(run,j) for j in jobs]
  for f in fs:f.result()
 files=[Path('.runs',a,k,n) for a,k in jobs for n in ['draft.py','final.py','prompt.txt','done.json']]
 for a,k in jobs:
  p=Path('.runs',a,k)
  assert json.load(open(p/'done.json'))['sha']==hashlib.sha256((p/'final.py').read_bytes()).hexdigest()
  assert json.load(open(p/'cleanup.json'))['rc']==0
  assert (p/'prompt.txt').read_text()==(Path(os.environ['O'])/'.runs/formal'/k/'prompt.txt').read_text()+json.load(open('suffix.json'))[a]
 with open('delivery.sha256','w') as f:subprocess.run(['sha256sum',*files],stdout=f,check=True)
 print('FROZEN',flush=True)
 for a in ['B0','B1','B2']:grade(a)
