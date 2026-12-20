from choose import *
import subprocess as sp,hashlib
from datetime import datetime
from zoneinfo import ZoneInfo
def main(g):
 filename='.sg_'+g;db=read(filename);prefix='SG_'+g
 generate(db,prefix);p=read(prefix+'决策-12-20.json')
 for k,v in p.items():
  cases={'All':list(range(1,len(v['ids'])+1))}
  for cap,rows in v['selected'].items():
   for method in ['First','Review','Formal']:
    cases[method+cap]=rows[method]
  db[k]['sets']=cases
 name=prefix+'.json';dump(name,db)
 with open(prefix+'冻结-12-20.txt','w') as h:
  print('#',datetime.now(ZoneInfo('Asia/Shanghai')).isoformat(),file=h)
  for f in [name,prefix+'决策-12-20.json',prefix+'标注-12-20.json','sgactual.py','choose.py','protocol.py']:
   print(hashlib.sha256(P(f).read_bytes()).hexdigest(),f,sep='  ',file=h)
if __name__=='__main__':main(sys.argv[1])
