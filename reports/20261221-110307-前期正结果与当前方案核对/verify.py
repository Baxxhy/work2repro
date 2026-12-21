from pathlib import Path
import csv
base = Path(__file__).resolve().parent.parent
def read(prefix, name):
    with next(base.glob(prefix+'-*/'+name+'*.csv')).open(encoding='utf-8-sig') as f:
        return list(csv.DictReader(f))
def total(rows,k):
    return sum(int(x[k]) for x in rows)
r = read('20261220-222347','逐题分歧')
print('任务、有分歧、分歧、查证、未决', len(r),sum(int(x['current'])>0 for x in r),*(total(r,k) for k in ('current','queried','unresolved')))
rs = [x for x in read('20261221-092516','逐题效果') if x['strict'] in ('0','1')]
for ds in ('TE','SG'):
    r = [x for x in rs if x['ds']==ds]
    print(ds, '任务、仓库、初稿、最终、新增、丢失',len(r),len(set(x['repo'] for x in r)),total(r,'before'),total(r,'strict'),sum(x['delta']=='1' for x in r),sum(x['delta']=='-1' for x in r))
r = [x for x in rs if x['ds']=='TE' and x['old_strict'] in ('0','1')]
print('TE 历史共同题、仓库、旧达标、新达标、旧有命中、新有命中',len(r),len(set(x['repo'] for x in r)),*(total(r,k) for k in ('old_strict','strict','old_hit','hit')))
q = read('20261221-105521','误删案例核对')
assert {x['任务'] for x in q}=={x['id'] for x in rs if x['delta']=='-1'}
print('误删任务、已提取要求',len(q), total(q,'已提取零参数异常义务'))
