"""Validate unmodified reference tests using real sites. Invoke on the local coordinator."""
import subprocess,sys,os,shlex,json
if not __debug__:raise RuntimeError('Checks require assertions')
from link_live import runtime
from pathlib import Path
host=sys.argv[1]
assert host in ['local','qmx','4x3090']
runid=sys.argv[2]
assert runid.isalnum()
cmd=[sys.executable,'live_worker.py',host,runid]
if host!='local':
 py='~/'+('anaconda3' if host=='qmx' else 'miniconda3')+'/envs/swtbench/bin/python'
 cmd=['ssh','-T','-o','ClearAllForwardings=yes','-o','StrictHostKeyChecking=yes','-o','BatchMode=yes',host,'cd ~/Baxxhy/BugReproduce/bench_preflight/live7985 && '+py+' -Bu live_worker.py '+host+' '+runid]
with subprocess.Popen(cmd,stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True) as proc:
 cid=proc.stdout.readline().strip()
 with runtime(cid,host):
  proc.stdin.write('ready\n')
  proc.stdin.flush()
  result=json.loads(proc.stdout.readline())
  assert result['host']==host and result['run']==runid and result['status']=='target_transition'
  print(json.dumps(result),flush=True)
  assert proc.wait()==0
