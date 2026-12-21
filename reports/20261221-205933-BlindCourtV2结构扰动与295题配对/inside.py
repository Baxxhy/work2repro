"""Runs only inside the isolated project container."""
import os,sys,ast,json,tempfile,subprocess as sp
from pathlib import Path
child=CHILD_CODE
def run(d):
 try:
  p=sp.run([sys.executable,'-B','-c',child],input=json.dumps(d),text=True,timeout=100,capture_output=True)
  return json.loads(p.stdout.strip().splitlines()[-1])
 except Exception as e:return dict(rc=98,items={},collection=[type(e).__name__])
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
for k,packet in json.load(sys.stdin).items():
 out[k]={}
 for name,d in packet.items():
  out[k][name]=mutations(run,d) if name=='mutate' else run(d)
print(json.dumps(out))
