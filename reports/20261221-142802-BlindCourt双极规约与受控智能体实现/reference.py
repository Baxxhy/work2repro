"""Historical matched tasks. Only after generation, never included in prompts."""
import json,csv
from pathlib import Path
D=Path(__file__).resolve().parent
old=next(D.parent.glob('20261220-154728-*'))
def load(d):
    with next(old.glob(d+'任务-*.csv')).open(encoding='utf-8-sig') as f:
        return {x['id']:x for x in csv.DictReader(f)}
sg,te=load('SG'),load('TE')
rows=[]
plan=json.loads((D/'plan.json').read_text())
for stage in ['smoke','contest']:
    for k in plan[stage]:
        ds='SG' if k in sg else 'TE'
        r=sg[k] if ds=='SG' else te[k]
        rows.append(dict(stage=stage,task=k,repo=r['repo'],dataset=ds,eligible=int(r['group']!='无配对'),
            hit=int(r['det']) if ds=='SG' else int(int(r['fp'])>0),
            strict=int(r['sound']) if ds=='SG' else int(r['group']=='有翻转且Head干净')))
with (D/'同题历史记录-12-21.csv').open('w',encoding='utf-8-sig',newline='') as f:
    w=csv.DictWriter(f,fieldnames=rows[0].keys(),lineterminator='\n');w.writeheader();w.writerows(rows)
for ds in ['SG','TE']:
    g=[r for r in rows if r['dataset']==ds and r['stage']=='contest']
    print(ds,len(g),len(set(r['repo'] for r in g)),sum(r['eligible'] for r in g),sum(r['strict'] for r in g))
