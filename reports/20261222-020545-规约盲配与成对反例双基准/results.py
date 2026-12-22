"""Recompute paired task outcomes from an export with no model replies or test bodies."""
import csv,json,sys
from pathlib import Path
from collections import Counter
def read(p):return json.loads(Path(p).read_text())
file=Path('版本判定-12-22.json')
if '--export' in sys.argv:
    from plan import tasks,folder
    samples=read('.cache/input.json')
    export={}
    for k in tasks():
        root=folder(k)
        au=read(root/'audit.json')
        versions=read('.scores/'+k+'.json')
        for arm,results in versions.items():
            for v,t in results.items():
                results[v]=dict(tests=t['tests'],decision={i:r['decision'] for i,r in t.get('trace',{}).items() if 'decision' in r})
        export[k]=dict(repo=samples[k]['repo'],dataset=samples[k]['benchmark'],versions=versions,
          identified=read(root/'match.json')['matched'],calls=len(list(root.glob('[1-6].json'))),
          edited=au['edited'],schema_change=bool(au.get('schema_change')),requested=au['requested'],
          distinct=sum(z['good']!=z['variant'] for z in au['pairs']),before=au['before'],after=au['after'])
    file.write_text(json.dumps(export,ensure_ascii=False,indent=1)+'\n')
data=read(file)
rows=[]
for k,d in data.items():
    sg=d['dataset']=='SG'
    ref,alt,ok=('gold',k.rsplit('_',1)[-1],'pass') if sg else ('head','base','passed')
    names={str(i) if sg else 'test_case_'+str(i) for i in range(3)}
    for arm in ['draft','paired']:
        vs=d['versions'][arm]
        target=vs[alt]['tests']
        gold=vs[ref]['tests']
        eligible=all(set(v['tests'])==names for v in vs.values())
        clean=all(gold.get(n)==ok for n in names)
        flips=sum(gold.get(n)==ok and (target.get(n) not in (None,ok) if sg else target.get(n)=='failed') for n in names)
        cross=any(any(t!=ok for t in v['tests'].values()) for a,v in vs.items() if a not in (ref,alt))
        ps=d['before' if arm=='draft' else 'after']
        rows.append(dict(key=k,repo=d['repo'],dataset=d['dataset'],arm=arm,eligible=eligible,clean=clean,
              hit=bool(flips),flips=flips,strict=eligible and clean and flips>0 and not cross,
              recorded=len(gold),ref_pass=sum(t==ok for t in gold.values()),no_decision=sum(t!=ok and n.split('_')[-1] not in vs[ref]['decision'] for n,t in gold.items()),
              probes=len(ps),covered=bool(ps),probe_ok=sum(p['ok'] for p in ps),
              **{f:d[f] for f in ['identified','edited','requested','schema_change','calls','distinct']}))
with open('逐题结果-12-22.csv','w',encoding='utf-8-sig') as f:
    writer=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator='\n')
    writer.writeheader();writer.writerows(rows)
for label in ('SG','TE'):
    draft,final=([r for r in rows if r['arm']==a and r['dataset']==label] for a in ('draft','paired'))
    assert len(draft)==len(final)==20
    for part in [draft,final]:
        print(label,part[0]['arm'],{c:sum(r[c] for r in part) for c in list(rows[0])[4:]})
    print('Win/tie/loss',Counter(int(y['strict'])-int(x['strict']) for x,y in zip(draft,final)))
    print('repositories',Counter(r['repo'] for r in final))
