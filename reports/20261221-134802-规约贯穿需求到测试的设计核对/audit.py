from pathlib import Path
import csv, json
p=Path(__file__).resolve().parent
r=p.parent
work=next(r.glob('20261221-014145-*/.work'))
with next(r.glob('20261221-092516-*/逐题效果-*.csv')).open(encoding='utf-8-sig') as f:
    tasks=[t for t in csv.DictReader(f) if t['strict'] in ['0','1']]
rows=[]
for t in tasks:
    obj=json.loads((work/t['id']/'review.json').read_text())
    assert obj['task_id']==t['id']
    clauses=obj['partition']['must_hold']
    expr=sum(any((c.get(k) or '').strip() for k in ('necessary_predicate','sufficient_predicate','relational_law')) for c in clauses)
    rows.append(dict(ds=t['ds'],id=t['id'],repo=t['repo'],clauses=len(clauses),expr=expr,has_clause=int(bool(clauses)),has_expr=int(bool(expr)),only_text=int(bool(clauses) and not expr),empty=int(not clauses),witness=int(int(t['certified'])>0),match=int(int(t['matched'])>0),alerts=int(int(t['alerts'])>0)))
assert len(rows)==len({x['id'] for x in rows})==604
with (p/'逐题字段-12-21.csv').open('w',encoding='utf-8-sig',newline='') as f:
    writer=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator='\n')
    writer.writeheader()
    writer.writerows(rows)
for ds in ['TE','SG','All']:
    group=[x for x in rows if x['ds']==ds or ds=='All']
    print(ds,len(group),len(set(x['repo'] for x in group)),{k:sum(x[k] for x in group) for k in list(rows[0])[3:]})
for x in rows:
    if x['id'] in ('0339-004','0339-008','0340-003','0340-007'):print(x)
