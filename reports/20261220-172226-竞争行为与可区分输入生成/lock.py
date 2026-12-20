from pathlib import Path
import datetime,hashlib
names="agent.py family.py compete.py solve.py run_agent.py freeze.py sg_runner.py te_runner.py inside.py 样本清单-12-20.csv 对照方案-12-20.md TE版本-12-20.txt 模型生成-12-20.json 反例与选例-12-20.json SG_probes.json TE_probes.json".split()
rows=[hashlib.sha256(Path(n).read_bytes()).hexdigest()+'  '+n for n in names]
now=datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=8))).isoformat()
f=Path('执行前冻结-12-20.txt')
assert not f.exists()
Path('.locktmp').write_text('\n'.join([now]+rows)+'\n')
Path('.locktmp').replace(f);print('frozen',now)
