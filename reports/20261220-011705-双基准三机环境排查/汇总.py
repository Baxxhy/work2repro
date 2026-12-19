"""统一标签后对比覆盖率。在诊断目录运行。"""
import csv,json,hashlib,itertools
from pathlib import Path as P
from collections import Counter
def get(k):
    return json.loads(P('.cache/'+k+'.json').read_text())
def put(name, rows):
    with open(name+'.csv','w',newline='') as f:
        w=csv.DictWriter(f,lineterminator='\n',fieldnames=rows[0])
        w.writeheader()
        w.writerows(rows)
hs=['local','qmx','4x3090']
data={h:get(h) for h in hs}
l,q,g=data.values()
extra=get('qmx-extra')
src={h:get(h+'-code') for h in hs}
verified=src['qmx']['verified']
assert verified==src['4x3090']['verified'] and len(verified)==433
assert all(d['tdd']==l['tdd'] and d['swt']==l['swt'] for d in data.values())
tdd=l['tdd']
swt=l['swt']
assert len(tdd)==449 and len(swt)==276 and len(swt.keys()&tdd.keys())==84
tags=get('actual')
assert set(swt)-set(tags)=={'psf__requests-3362'}
reg=json.loads((P.home()/'Baxxhy/BugReproduce/brt6/.runtime/official_container_registry.json').read_text())
tags['psf__requests-3362']=reg['instances']['psf__requests-3362']['image']
assert all(t==tags[i] for i,t in extra['rq4_bm'].items()) and len(extra['rq4_bm'])==123
assert all(extra['registry'][i]==t for i,t in extra['recovery'].items())
assert set(extra['registry'])==set(swt)
cases=[]
for name,ids,mp in [('TDD',tdd,{i:'sweb.eval.x86_64.'+i+':latest' for i in tdd}),
                    ('Lite-local',swt,tags),('Lite-qmx',swt,extra['registry']),
                    ('Lite-3090',swt,g['validation']),('Verified-3090',verified,g['validation'])]:
    rows=[]
    for i in sorted(ids):
        t=mp[i]
        r=dict(scope=name,id=i,base=ids[i],tag=t)
        for host in hs:r[host]=data[host]['images'].get(t,'')
        if name=='TDD':r['qmx_checked']=int(q['ready'].get(i)==r['qmx'])
        else:r['qmx_checked']=''
        rows.append(r)
    cases.extend(rows)
    print(name,len(rows),len(set(r['tag'] for r in rows)),[sum(bool(r[h]) for r in rows) for h in hs])
put('三机逐任务镜像',cases)
grades={x['id']:x['final'] for x in csv.DictReader(open('TDD本机重评.csv'))}
put('远端阻断',[dict(host='4x3090',scope='TDD',id=i,reason=reason,old_sha='',retry_sha='',resolved=grades[i]) for i,reason in sorted(g['errors'].items())]+[dict(host='qmx',scope='Lite',id=i,reason=v[0],old_sha=v[1],retry_sha=v[2],resolved=int(v[3])) for i,v in q['recovery'].items()])
info={h:{k:v for k,v in d.items() if k not in ('images','swt','tdd','validation','errors','recovery','old_success','ready')} for h,d in data.items()}
info['qmx']['initial_resolved']=len(q['old_success'])
info['qmx']['dec_bm25_same_tag']=len(extra['rq4_bm'])
info['4x3090']['wheel_by_copy']=get('4x3090-extra')['wheels']
info['diff']={}
for name,x,y in [('TDD-local-qmx',src['local']['active_tdd'],src['qmx']['tdd']),('TDD-local-3090',src['local']['active_tdd'],src['4x3090']['active_tdd']),('SWT-local-3090',src['local']['swt'],src['4x3090']['swt']),('SWT-local-qmx-rq4',src['local']['swt'],src['qmx']['active_swt'])]:
    info['diff'][name]={k:[x.get(k),y.get(k)] for k in sorted(x.keys()|y.keys()) if x.get(k)!=y.get(k)}
P('三机采样.json').write_text(json.dumps(info,indent=2,ensure_ascii=False)+'\n')
print('overlap',set(g['errors']) & {i for i in grades if i.startswith(('sympy__','sphinx-doc__','pytest-dev__'))})
