import csv,collections
rows=list(csv.DictReader(open('直出全量-12-20.csv')))
assert len(rows)==len({(r['instance'],r['spec']) for r in rows})==291
out=csv.writer(open('全量分项目-12-20.csv','w'),lineterminator='\n')
out.writerow(['项目','规格','Sound','正确版误报','仅因控制未过','漏检','漏检零覆盖','漏检部分','漏检全覆盖','漏检未知','全部控制触发'])
groups=collections.defaultdict(list)
for r in rows:
 groups[r['instance'].split('.')[0]].append(r)
 r['only']=str(int(sum(int(r[k]) for k in ('sound','fp','miss'))==0))
 assert int(r['only'])<=int(r['control'])
 assert sum(int(r[k]) for k in ('sound','fp','miss','only'))==1
for name,g in [*sorted(groups.items()),('合计',rows)]:
 m=[r['hit'] for r in g if r['miss']=='1']
 out.writerow([name,len(g),*[sum(int(r[k]) for r in g) for k in ('sound','fp','only','miss')],sum(v!='' and float(v)==0 for v in m),sum(v!='' and 0<float(v)<1 for v in m),sum(v!='' and float(v)==1 for v in m),m.count(''),sum(int(r['control']) for r in g)])
print(collections.Counter(r['gold_kind'] for r in rows if int(r['fp'])))
