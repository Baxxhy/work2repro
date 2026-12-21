"""Runs only inside the isolated project container."""
import os,sys,ast,json,tempfile,subprocess as sp
from pathlib import Path
child=CHILD_CODE
def run(d):
 try:
  p=sp.run([sys.executable,'-B','-c',child],input=json.dumps(d),text=True,timeout=100,capture_output=True)
  return json.loads(p.stdout.strip().splitlines()[-1])
 except Exception as e:return dict(rc=98,items={},collection=[type(e).__name__])
out={}
for k,packet in json.load(sys.stdin).items():
 out[k]={}
 for name,d in packet.items():
  out[k][name]=run(d)
print(json.dumps(out))
