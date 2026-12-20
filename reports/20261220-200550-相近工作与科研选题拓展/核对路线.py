"""Compare two archived policies case by case. No new generation or execution."""
import csv, collections, pathlib, sys
p = pathlib.Path(sys.argv[1]) if len(sys.argv)>1 else pathlib.Path('../20261220-190122-从需求到可执行测试文献重审与实证/触发逐例-12-20.csv')
rows = list(csv.DictReader(p.open(encoding='utf8')))
assert len(rows) == len({x['task'] for x in rows}) == 28
groups = collections.Counter(r['group'] for r in rows)
assert sorted(groups.values()) == [3,6,8,11]
hits = {k:{r['task'] for r in rows if r[k]=='hit'} for k in ('note','activation','self','rule','symbol')}
print('groups',dict(groups))
print('hits',{k:len(v) for k,v in hits.items()})
a,b = hits['note'],hits['activation']
print('shared',len(a&b),'neither',len(rows)-len(a|b),'note only',sorted(a-b),'activation only',sorted(b-a))
assert a-b=={'test_deprecated_fields_S15'} and b-a=={'test_deprecated_fields_S17'} and len(a&b)==6
with open('同分方法逐题对照-12-20.csv','w',encoding='utf8',newline='') as f:
 w=csv.writer(f,lineterminator='\n')
 w.writerow(['任务','功能组','独立审查','触发检查','配对结果'])
 for r in rows:
  t=r['task']
  w.writerow([t,r['group'],r['note'],r['activation'],'共同命中' if t in a&b else '仅独立审查' if t in a else '仅触发检查' if t in b else '均未命中'])
