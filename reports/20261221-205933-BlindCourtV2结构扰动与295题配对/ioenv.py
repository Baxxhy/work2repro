from capacity import limited
from pathlib import Path
import json,os,subprocess as sp,sys,tempfile,hashlib
D=Path(__file__).resolve().parent
def read(f):return json.loads(Path(f).read_text())
def save(f,obj):
    f.parent.mkdir(exist_ok=True,parents=True)
    with tempfile.NamedTemporaryFile('w',dir=f.parent,delete=False) as tmp:
        json.dump(obj,tmp,ensure_ascii=False,sort_keys=True,indent=1)
    os.replace(tmp.name,f)
db=read(D/'.public.json')
def sg(k):return '__' in k
def entries(k):
    return [s.removeprefix('/testbed/').removeprefix('/root/my_repo/') for s in db[k]['entries']]
@limited('SG_SLOTS',16)
def remote(k,operation,**data):
    cmd=['ssh','-o','BatchMode=yes','-o','ClearAllForwardings=yes','-o','ConnectTimeout=20','4x3090','cd /root/Baxxhy/work2/benchmarks/SpecGuardBench/bc-1221-205933 && python3 remote.py']
    payload=dict(key=k,operation=operation,entries=entries(k),sg=True,**data)
    return json.loads(sp.check_output(cmd,input=json.dumps(payload),text=True,timeout=1800).strip().splitlines()[-1])
@limited('TE_SLOTS',20)
def te(k,packet,score=False):
    cmd=[sys.executable,'-B',str(D/'te_eval.py')]+(['--score'] if score else [])
    lines=sp.check_output(cmd,input=json.dumps({k:packet}),text=True,timeout=1800)
    return {side:x[k] for task,side,x in map(json.loads,lines.splitlines()) if task==k}
