from pathlib import Path
import sys
sys.path.insert(0,'deepagents_base')
from backend import *
guard()
for k in read('experiment_config.json')['smoke']:
 sg='__' in k
 box=Box(read('.private/runtime.json')[k],Path('.fixture',k),sg)
 try:
  if sg:
   from main import runner
   assert not box.raw('bash','-c','cat >/tmp/check.py',stdin=runner.encode()).returncode
  src='target=len\ndef build_cases():return [{"args":("abc",),"kwargs":{}}]\ndef check_case(case):assert target(*case["args"])==9' if sg else 'def test_demo():assert len("abc")==9'
  name='/tmp/test_delivery.py'
  assert not box.write(name,src).error
  cmd='python /tmp/check.py' if sg else 'python -m pytest -q '+name
  first=box.execute(cmd)
  assert first.exit_code and ('AssertionError' in first.output or 'assert 3 == 9' in first.output),first.output[-190:]
  assert not box.edit(name,'==9','==3').error
  second=box.execute(cmd)
  assert second.exit_code==0 and box.snapshot().decode()==src.replace('==9','==3')
  print(k,first.exit_code,second.exit_code)
 finally:box.close()
