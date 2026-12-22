import sys
sys.path.insert(0,'deepagents_base')
from backend import *
guard()
for k,r in read('.private/live.json').items():
 if r.get('builds'):
  b=Box(r,Path('.verify',k),True)
  try:
   pkg=read('.private/input.json')[k]['entries'][0].split(':')[0].split('/')[-2]
   imports=[s for s in read('.private/input.json')[k]['entries'][0].split(':')[0].split('/') if s not in ['src','lib']]
   out=b.raw('python','-c','import importlib;print(importlib.import_module('+repr(imports[0])+').__file__)')
   print(k,out.returncode,out.stdout[-110:],out.stderr[-130:],flush=True)
  finally:b.close()
