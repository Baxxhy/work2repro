"""An empty first response can be retried once by sacrificing the edit call."""
import json,concurrent.futures as futures
from pathlib import Path
from model import ask
from runner import run
from prompts import PLAN
from bridge import distinguish

def repair(item):
    k,t=item
    folder=Path('.runs',k,'full')
    first=folder/'1.json'
    if not first.exists() or (folder/'test_delivery.py').exists():return
    try:cases=json.loads(json.loads(first.read_text())['answer'],strict=False)['cases']
    except (ValueError,KeyError):cases=[]
    if cases:return
    def shifted(d,n,instr,ctx,as_json=True):
        if n==4:return 'KEEP'
        if n==1:
            instr='Previously no parseable cases were returned. Return one concrete example, nonempty. '+PLAN
        return ask(d,n+1,instr,ctx,as_json)
    print(k,run(t,folder,'full',call=shifted))
if __name__=='__main__':
    items=json.loads(Path('.cache/input.json').read_text()).items()
    with futures.ProcessPoolExecutor(3) as pool:list(pool.map(repair,items))
