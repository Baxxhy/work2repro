from backend import *
import concurrent.futures as cf
guard()
envs=read('.private/runtime.json');excluded=read('exclusions.json')
def check(k):
    r=envs[k];p=Path('.checks',k)
    b=Box(r,p,'__' in k)
    try:
        info=b.raw('bash','-c','set -e;test ! -w .;test ! -e .git;test ! -e /var/run/docker.sock;test -z "$(find . -name .git -print -quit)";which python3;rg --version;python -c "import pytest";test ! -w /;test -w /tmp;test -w /large_tool_results')
        assert not info.returncode,info.stderr
        if excluded.get(k):
            assert not b.raw('python','-c','import os,sys;assert not any(os.path.isfile(x) for x in sys.argv[1:])',*excluded[k]).returncode
        assert b.upload_files([('/tmp/da_check',b'hello')])[0].error is None
        assert b.raw('cat','/tmp/da_check').stdout==b'hello'
        assert b.download_files(['/tmp/da_check'])[0].content==b'hello'
        assert b.raw('bash','-c','touch .da_forbidden').returncode
        assert b.raw('bash','-c','test ! -f /tmp/test_delivery.py').returncode==0
        return k,'ok'
    finally:b.close()
with cf.ThreadPoolExecutor(6) as pool:
    futures={pool.submit(check,k):k for k in envs}
    for f in cf.as_completed(futures):
        try:print(*f.result(),flush=True)
        except Exception as ex:print(futures[f],'failed',repr(ex),flush=True)
