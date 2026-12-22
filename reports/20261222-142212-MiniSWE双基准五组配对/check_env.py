from base import *
check()
def smoke(k):
    e=Repo(k,Path('.cache/check',k))
    r=e.raw('pwd;which python; python -c "import sys;print(sys.version)";test ! -e /testbed/.git && test ! -e /root/my_repo/.git')
    print(k,r['returncode'],r['output'][:95],flush=True)
    e.cleanup()
parallel(smoke,TASKS,10)
