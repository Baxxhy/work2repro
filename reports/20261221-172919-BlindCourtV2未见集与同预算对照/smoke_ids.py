from ioenv import *
import csv
ids=read(D/'excluded_dev_tasks.json')['directed']
chosen=[]
for name in ['pandas-dev__','astropy__','scikit-learn__','matplotlib__']:
    chosen.append(next(k for k in ids if k.startswith(name) and any(i[:15] in ('20261221-142802','20261221-165755','20261221-155127') for i in ids[k])))
chosen+=['0008-001','0339-002','0650-000','0007-000']
assert len(set(chosen))==8 and set(chosen)<=ids.keys()
save(D/'smoke_ids.json',chosen)
