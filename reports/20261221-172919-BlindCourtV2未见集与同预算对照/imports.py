from ioenv import *
from concurrent.futures import ThreadPoolExecutor
def check(k):
    r=remote(k,'import')
    print(k,r,flush=True)
    return r
if __name__=='__main__':
    with ThreadPoolExecutor(4) as p:save(D/'imports.json',list(p.map(check,read('smoke_ids.json')[:4])))
