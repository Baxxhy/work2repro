from assess_second import *
import time
def wait(k):
    for _ in range(450):
        if list(path(k).glob('*-second.json')):
            r=assess(k)
            stamp(k,r['old_strict'],r['strict'],r['head_fail'])
            return
        time.sleep(2)
    raise TimeoutError(k)
with ThreadPoolExecutor(11) as pool:list(pool.map(wait,keys))
