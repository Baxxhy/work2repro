from retry import task
from grade_retry import assess
from concurrent.futures import ProcessPoolExecutor
def rerun(k):
    task(k)
    print(assess(k),flush=True)
if __name__=='__main__':
    with ProcessPoolExecutor(2) as pool:list(pool.map(rerun,['0007-000','0059-000']))
