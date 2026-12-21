"""Compare the same fault hypothesis/slot across the two selectors."""
from plan import read,save
from diagnose import dump
import csv
from collections import Counter
from pathlib import Path

def main():
    plans=read('输入方案-12-22.json')
    with open('逐条条件与执行-12-22.csv',encoding='utf-8-sig') as f:
        rows={(r['id'],int(r['slot']),r['arm']):r for r in csv.DictReader(f)}
    data=[];stage=Counter()
    for k,t in plans.items():
        for i,l in enumerate(t['log']):
            b,c=l['mutation'],l['z3']
            if b==c:continue
            dropped=set(b)-set(c)
            added=set(c)-set(b)
            flip=[name for name in b.keys()&c.keys() if b[name]!=c[name]]
            kind='repair' if not l['model_sufficient'] else 'drop_only' if not flip and not added else 'alternative'
            r=dict(id=k,slot=i,kind=kind,removed=' '.join(sorted(dropped)),added=' '.join(sorted(added)),
                   flipped=' '.join(sorted(flip)))
            for a in ('mutation','z3'):
                x=rows[k,i,a]
                for key in ('readback','separates','observed','diff','flip','rejected','ref','fault'):
                    r[a+'_'+key]=x[key]
            data.append(r)
            stage[kind]+=1
    dump('条件改动明细-12-22.csv',data)
    print('conditions',len(data),'tasks',len({r['id'] for r in data}),'classes',dict(stage))
    for a in ('mutation','z3'):
        print(a,{key:sum(r[a+'_'+key]=='True' for r in data) for key in
            ('readback','separates','observed','diff','flip','rejected')})
if __name__=='__main__':main()
