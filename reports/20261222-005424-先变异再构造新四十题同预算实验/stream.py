"""Complete the constructor stage in parallel as first-stage responses become available."""
import time,sys
from concurrent.futures import ThreadPoolExecutor
from construct import schedule,read,Path

def main(workers):
    remaining=read('.cache/input.json')
    end=time.monotonic()+1200
    jobs=[]
    with ThreadPoolExecutor(workers) as pool:
        while remaining and time.monotonic()<end:
            for k,t in list(remaining.items()):
                if all(Path('.runs',k,a,'result.json').exists() for a in ['direct','mutation','driver']):
                    for fn,*args in schedule(k,t):
                        jobs.append((k,args[-1],pool.submit(fn,*args)))
                    remaining.pop(k)
                    print(k,'queued',len(jobs),'missing',len(remaining),flush=True)
            if remaining:time.sleep(4)
        failed=[]
        for k,a,f in jobs:
            if f.exception():failed.append((k,a,str(f.exception())[:120]))
    print('incomplete',list(remaining),failed)
    if remaining or failed:raise SystemExit(1)
if __name__=='__main__':main(int(sys.argv[1]))
