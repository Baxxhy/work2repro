from design import *
from datetime import datetime
from zoneinfo import ZoneInfo
import hashlib
tests=read('SG_api.json')
assert len(tests)==8
for name in ('Review','Micro'):
 for k,v in read(name+'.json').items():
  assert tests[k]['Dual']['cases']==tests[k]['Adapter']['cases']==v['cases'] and len(v['cases'])==4
  tests[k][name]=v
dump('SG_isolated.json',tests)
dump('修订测试-12-20.json',{k:{a:v for a,v in arms.items() if a in ['Review','Micro']} for k,arms in tests.items()})
log={k:{a:read(Path('.work')/k/(a+'.json')) for a in ('Review','Micro','patch','patchfix')} for k in tests}
dump('模型记录-12-20.json',log)
files=['SG_isolated.json','修订测试-12-20.json','模型记录-12-20.json','sg_solo.py','solo.py','inside.py','原位初验-12-20.jsonl','原位复验-12-20.jsonl','原位诊断-12-20.jsonl','revise.py','补验预案-12-20.md']
with open('评测冻结-12-20.txt','w') as h:
 print('#',datetime.now(ZoneInfo('Asia/Shanghai')).isoformat(),file=h)
 for f in files:print(hashlib.sha256(Path(f).read_bytes()).hexdigest(),f,sep='  ',file=h)
