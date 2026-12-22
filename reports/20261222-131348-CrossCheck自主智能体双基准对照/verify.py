"""Verify that the same seed and one cost ceiling are used, recompute outcomes offline."""
import json,hashlib,subprocess,sys
from pathlib import Path
from plan import read
def verify():
    ks=Path('sample.txt').read_text().split()
    assert not set(ks)&set(read('exclude.json'))
    assert len(set(ks))==40 and sum('__' in k for k in ks)==20
    data=read('版本与机制-12-22.json')
    assert set(ks)==set(data)
    for k in ks:
        a=data[k]['arms']
        assert set(a)=={'00','10','01','11','seed0','seed1'}
        for label,v in a.items():
            assert v['calls']==(3 if label.startswith('seed') else 6)
            assert set(v['versions'])==set(a['00']['versions'])
            assert v['check']==v['positive']+v['cross']
            assert 0<=v['escaped']<=v['cross']
            if label in ['01','11','10','00']:
                parent=a['seed'+label[0]]
                assert all(parent[c]==v[c] for c in ('pairs','same','obs','instrumented','search'))
                if not v['edited']:assert parent['sha']==v['sha']
    if Path('冻结测试-12-22.json').exists():
        for k,arms in read('冻结测试-12-22.json').items():
            for a,src in arms.items():assert hashlib.sha256(src.encode()).hexdigest()==data[k]['arms'][a]['sha']
    prev={p:p.read_bytes() for p in Path().glob('*-12-22.csv')}
    subprocess.run([sys.executable,'compare.py'],check=True)
    assert all(p.read_bytes()==s for p,s in prev.items())
    print('verified 40 tasks, 160 final suites, 80 paired seeds')
if __name__=='__main__':verify()
