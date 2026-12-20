from pathlib import Path
import sys
src=Path('sg_runner.py').read_text()
if sys.argv[1]=='review':
 src=src.replace('SG_probes.json','SG_review.json')
elif sys.argv[1]=='pytest':
 src=src.replace('SG_probes.json','SG_review_pytest.json').replace("inside.py","pytest_inside.py")
elif sys.argv[1]=='snapshot':
 code=Path('inside.py').read_text().replace('return dict(observed=obs,','return dict(snapshot=[fingerprint(x) for x in y],observed=obs,')
 prefix=Path('snapshot.py').read_text()
 src=src.replace("Path('inside.py').read_text()",repr(prefix+'\n'+code))
 src=src.replace("'gold':'',","'gold':'','repeat':'',").replace("len(variants)-1","len(variants)-2")
else:raise ValueError()
exec(compile(src,'sg_runner.py','exec'),dict())
