"""One-shot exit dependency for the authorized experiment."""
import os,select,sys,time,subprocess,json,urllib.request
from pathlib import Path
fd=os.pidfd_open(int(sys.argv[1]))
select.select([fd],[],[])
os.close(fd)
subprocess.run([sys.executable,'-B','summarize.py'],check=True,stdout=subprocess.DEVNULL)
subprocess.run([sys.executable,'-B','verify_results.py','--write'],check=True,stdout=subprocess.DEVNULL)
subprocess.run([sys.executable,'-B','finish.py'],check=True)
for attempt in range(3):
    result=subprocess.run(['bash','publish.sh','队列结束汇总'],text=True,capture_output=True)
    if result.returncode==0:break
    print(result.stderr[-300:],flush=True)
    time.sleep(20)
result.check_returncode()
sha=result.stdout.strip().splitlines()[-1].split()[0]
print('published',sha,flush=True)
time.sleep(60)
url='https://api.github.com/repos/Baxxhy/work2repro/actions/runs?head_sha='+sha
with urllib.request.urlopen(url,timeout=45) as res:
    states=[(x['id'],x['status'],x['conclusion']) for x in json.load(res)['workflow_runs']]
print('CI',states,flush=True)
