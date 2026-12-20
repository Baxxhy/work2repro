from auto import *
import datetime,hashlib
h={}
for p in sorted(Path('.work').glob('*/*.exhausted')):
 h.setdefault(p.parent.name,{})[p.stem]=json.loads(p.read_text())
dump('超预算-12-20.json',h)
files='试验方案-12-20.md 抽样清单-12-20.csv agent.py audit.py auto.py freeze.py logic.py recover.py inputs.py export_specs.py inside.py te_runner.py sg_runner.py score.py 生成记录-12-20.json 断言决策-12-20.json 超预算-12-20.json TE版本-12-20.txt TE_probes.json SG_probes.json'.split()
with open('执行前冻结-12-20.txt','w') as out:
 print(datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=8))).isoformat(),file=out)
 for f in files:print(hashlib.sha256(Path(f).read_bytes()).hexdigest(),f,file=out)
print('extra',list(h))
