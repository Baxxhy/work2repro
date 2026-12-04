import json,csv,sys
from pathlib import Path
p=Path(__file__).resolve().parent
mode=sys.argv[1] if len(sys.argv)>1 else 'generated'
rows=json.loads((p/(mode+'.json')).read_text())
out=[]
for old,new in zip(rows[::2],rows[1::2]):
    assert (old['name'],old['suite'],old['impl'])==(new['name'],new['suite'],'before') and new['impl']=='after'
    a={c['name']:c['status'] for c in old['cases']}
    b={c['name']:c['status'] for c in new['cases']}
    assert a.keys()==b.keys()
    good=new['exit']==0 and all(v=='pass' for v in b.values())
    distinguishing=[k for k in a if b[k]=='pass' and a[k]=='failure']
    out.append(dict(task=new['name'],suite=new['suite'],cases=len(a),passed_fixed=sum(v=='pass' for v in b.values()),valid=good,distinguishing=len(distinguishing),detected=bool(good and distinguishing)))
with (p/(('提示组' if mode=='cue' else '')+'逐套对照-12-04.csv')).open('w') as f:
    w=csv.DictWriter(f,fieldnames=out[0],lineterminator='\n');w.writeheader();w.writerows(out)
print(*out,sep='\n')
