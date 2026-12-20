"""Post-hoc isolated replay of the single free-review success. No new calls or scores."""
from pathlib import Path
source=Path('te_runner.py').read_text()
k='0666-000'
inside=Path('inside.py').read_text().replace("16 if a=='grid' else 3","3")
source=source.replace("(D/'inside.py').read_text()","isolated")
line="else:pool=json.load(open(D/'TE_probes.json'))"
assert source.count(line)==1
source=source.replace(line,"else:pool={winner:packet}")
packet={'free':(Path('.suites')/k/'test_free.py').read_text()}
exec(compile(source,'te_runner.py','exec'),dict(__file__=__file__,winner=k,isolated=inside,packet=packet))
