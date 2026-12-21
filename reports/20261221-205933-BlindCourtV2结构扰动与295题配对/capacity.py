import os,fcntl,time,random,contextlib
from pathlib import Path
@contextlib.contextmanager
def slot(name,default):
    folder=Path(__file__).resolve().parent/'.limits'
    folder.mkdir(exist_ok=True)
    limit=int(os.environ.get(name,default))
    while True:
        for j in range(limit):
            with (folder/(name+str(j))).open('a') as f:
                try:fcntl.flock(f,fcntl.LOCK_EX|fcntl.LOCK_NB)
                except BlockingIOError:continue
                yield
                return
        time.sleep(.4+random.random())
def limited(name,default):
    def decorate(fn):
        def wrapped(*args,**kw):
            with slot(name,default):return fn(*args,**kw)
        return wrapped
    return decorate
