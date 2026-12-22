import sys,subprocess,concurrent.futures as cf,random
from pathlib import Path
def job(j):
    arm,k=j
    if Path('.runs',arm,k,'done.json').exists():return
    r=subprocess.run([sys.executable,'-u','review.py',arm,k])
    print(arm,k,r.returncode,flush=True)
jobs=[(arm,k) for k in Path('sample.txt').read_text().split() for arm in ('Review','D1','D2','Full')]
random.Random(20261222).shuffle(jobs)
with cf.ThreadPoolExecutor(14) as ex:list(ex.map(job,jobs))
