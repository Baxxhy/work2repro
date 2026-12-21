import os,time,sys
from pathlib import Path
from plan import batch,tasks,save,folder
from pairing import generate
from scoring import check_env

def work(k):
    if (folder(k)/'delivery.json').exists():return 'cached'
    return generate(k)

if __name__=='__main__':
    check_env()
    keys=tasks()
    # transport errors leave no reply on disk; reruns reuse exact-prompt results
    batch(work,keys,int(sys.argv[1]))
    save('.cache/generation.finished',{'missing':[k for k in keys if not (folder(k)/'delivery.json').exists()]})
