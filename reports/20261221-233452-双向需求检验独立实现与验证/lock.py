"""Snapshot every delivery and draft before loading evaluation versions."""
import json,hashlib
from pathlib import Path
from model import save

def freeze(root):
    trials={}
    for k in Path('sample.txt').read_text().split():
        trials[k]={}
        for arm in ['self','full']:
            d=root/k/arm
            assert (d/'test_delivery.py').exists(),(k,arm)
            for stage,f in [('draft','draft.py'),('final','test_delivery.py')]:
                trials[k][arm+'_'+stage]=(d/f).read_text()
    return trials

if __name__=='__main__':
    test=freeze(Path('.runs'))
    path=Path('.cache/locked.json')
    if path.exists():assert test==json.loads(path.read_text())
    else:save(path,test)
    save('交付哈希-12-21.json',{k:{a:hashlib.sha256(c.encode()).hexdigest() for a,c in group.items()} for k,group in test.items()})
