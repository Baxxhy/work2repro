from pathlib import Path
import csv,json
D=Path(__file__).resolve().parent
def read(f):return json.loads((D/f).read_text())
data=read('配对评分-12-21.json')
keys=read('正式对照抽样-12-21.json')
assert len(set(keys))==len(keys)==30 and keys==[x['task']for x in data]
assert len({x['repo']for x in data})==28
arms=['common','self','agent']
rows=[]
for x in data:
    g=x['grades']
    row=dict(benchmark=x['benchmark'],task=x['task'],repo=x['repo'],syntax_fix=int(x['syntax_fix']))
    for a in arms:
        t=g[a]
        assert 0<=t['calls']<=8
        assert t['strict']==int(t.get('clean',0) and t['hit'] and not t.get('cross',0))
        if x['benchmark']=='TE':
            assert t['hit']==int(bool(t.get('f2p')))
        else:
            assert t.get('FP',0)==t['eligible']-t.get('clean',0)
            assert t.get('Miss',0)==t['eligible']-t['hit']
        for k in ('strict','eligible','clean','hit','calls','errors','cached'):
            row[a+'_'+k]=t.get(k,0)
        row[a+'_same']=int(t['code_sha']==g['common']['code_sha'])
        if x['benchmark']=='SG':
            row[a+'_false_positive']=t.get('FP',0)
            row[a+'_miss']=t.get('Miss',0)
        else:
            f=set(t.get('f2p',[]))
            row[a+'_f2p']=len(f)
            row[a+'_kept']=len(f&set(g['common'].get('f2p',[])))
    row.update(x['agent_audit'])
    rows.append(row)
fields=list(dict.fromkeys(k for r in rows for k in r))
with (D/'三十题逐题对比-12-21.csv').open('w',encoding='utf-8-sig',newline='')as f:
    w=csv.DictWriter(f,fieldnames=fields,lineterminator='\n');w.writeheader();w.writerows(rows)
out={}
for b in ['SG','TE','TE_without_repair']:
    r=[x for x in rows if x['benchmark']==b[:2] and (b!='TE_without_repair' or not x['syntax_fix'])]
    assert len(r)==(14 if b=='TE_without_repair' else 15)
    z=out[b]={'tasks':len(r),'repos':len({x['repo'] for x in r})}
    for k in r[0]:
        if isinstance(r[0][k],int):z[k]=sum(t[k]for t in r)
    z['triggered']=sum(bool(t['executed_witnesses'])for t in r)
    z['fallback']=sum(t['delivery']=='fallback'for t in r)
    for a in ['self','agent']:
        z[a+'_rescued']=sum(t[a+'_strict']>t['common_strict']for t in r)
        z[a+'_lost']=sum(t[a+'_strict']<t['common_strict']for t in r)
        z[a+'_wins']=sum(t[a+'_strict']>t[('self' if a=='agent' else 'agent')+'_strict']for t in r)
    print(b,'strict common/self/agent',*[z[a+'_strict']for a in arms], 'triggered',z['triggered'])
(D/'指标汇总-12-21.json').write_text(json.dumps(out,indent=2)+'\n')
