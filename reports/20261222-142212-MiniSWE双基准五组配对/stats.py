from chain import *
from collections import Counter
def present():
    print(Counter(r['repo'] for r in scores if r['bench']=='SG' and r['arm']=='B0'))
    print([r['repo'] for r in scores if r['bench']=='TE' and r['arm']=='B0'])
    for a in ('B0','B1','D1','D2','D1R','Full'):
        g=[r for r in usage if r['arm']==a]
        print(a,*(round(sum(float(x[i]) for x in g)/40,2) for i in ('steps','tools','tokens','wall')),Counter(x['status'] for x in g))
    for a in ('Full','D1'):
        g=[r for r in rels if r['arm']==a]
        print(a,[(r['task'].split('.')[-1],r['kind'],r['quote'],r['final_bindings']) for r in g if int(r['final_bindings'])])
    d=read('正式判定-12-22.json')
    for k in keys:
        if any(cases(k,a,v['versions'])['strict'] for a,v in d[k].items()):
            print(k.split('.')[-1],','.join(a for a,v in d[k].items() if cases(k,a,v['versions'])['strict']))
    print('changed',sum(x['initial']!=x['final'] for x in usage))
    print('loops',sum(int(x['unrecognized'])>0 for x in table('B0轨迹')))
    print('overruns',[x['arm']+x['task'][:5] for x in usage if int(x['tokens'])>300000])
present()
