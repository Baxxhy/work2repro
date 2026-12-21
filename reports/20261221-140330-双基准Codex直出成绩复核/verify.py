import csv
from pathlib import Path
from collections import Counter
root=Path(__file__).resolve().parent.parent
def load(pattern):
    with next(root.glob(pattern)).open(encoding='utf-8-sig') as f:
        return list(csv.DictReader(f))
def total(rows,k):
    return sum(int(r[k]) for r in rows)
def info(name,rows,success):
    print(name,'任务',len(rows),'项目',len({x['repo'] for x in rows}),'达标',len(success),'达标项目',len({x['repo'] for x in success}))
lite=load('20261214-103831-*/逐题核验.csv')
full=load('20261220-154728-*/SG任务-*.csv')
te=load('20261220-154728-*/TE任务-*.csv')
prs=load('20261220-154728-*/TE逐PR-*.csv')
bc=load('20261221-092516-*/逐题效果-*.csv')
for data in (lite,full,te):
    assert len(data)==len({x['id'] for x in data})
good=[x for x in lite if x['h_sound']=='True']
info('SG Lite',lite,good)
print('目标触发',sum(x['h_det']=='True' for x in lite),'正确版失败',sum(x['h_gold']=='True' for x in lite),'达标目标状态',Counter(x['h_mk'] for x in good))
info('SG Full',full,[x for x in full if x['sound']=='1'])
print('全量目标触发',total(full,'det'),'正确版失败',total(full,'fp'))
ok=[r for r in te if r['group']=='有翻转且Head干净']
info('TE Lite',te,ok)
print(Counter(t['group'] for t in te))
print('配对',sum(r['group']!='无配对' for r in te),'Head 通过',total(te,'pp')+total(te,'fp'),'计分用例',total(te,'n'),'翻转',total(te,'fp'))
print('PR',len(prs),'有翻转',total(prs,'flip'),'严格PR',total(prs,'prstrict'))
for ds in ('SG','TE'):
    paired=[x for x in bc if x['ds']==ds and x['strict'] in ('0','1')]
    common=[x for x in paired if x['old_strict'] in ('0','1')]
    print('本地同稿',ds,len(paired),total(paired,'before'),total(paired,'strict'))
    print('历史共同题',ds,len(common),total(common,'old_strict'),total(common,'strict'))
    if ds=='TE': print('共同题至少一次翻转',total(common,'old_hit'),total(common,'hit'))
