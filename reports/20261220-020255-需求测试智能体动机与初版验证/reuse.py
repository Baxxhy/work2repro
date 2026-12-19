from pathlib import Path
base=Path(__file__).resolve().parent
for arm in ['review','formal','direct']:
 d=base.parent/(base.name+'-'+arm)
 f=d/'isolated.py'
 f.write_text(f.read_text().replace('timeout=180','timeout=600'))
 f=d/'plan.py'
 src=(base/'plan.py').read_text().replace('    trace=[]\n    for step in range(2):','    memo=dest/"audit.json"\n    trace=json.loads(memo.read_text()) if memo.exists() else []\n    for step in range(0 if trace else 2):')
 f.write_text(src)
