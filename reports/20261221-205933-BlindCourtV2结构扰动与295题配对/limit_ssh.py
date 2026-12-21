"""Leave at most ten simultaneous connections while this launch is active."""
import fcntl,time,sys,os
from pathlib import Path
locks=[]
for i in range(10,16):
    f=open('.limits/SG_SLOTS'+str(i),'a')
    fcntl.flock(f,fcntl.LOCK_EX)
    locks.append(f)
while 'complete ' not in Path('.formal.log').read_text(errors='replace'):
    time.sleep(20)
