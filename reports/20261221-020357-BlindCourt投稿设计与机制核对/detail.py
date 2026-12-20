import sys,csv,json
from pathlib import Path as P
root=P(sys.argv[1])
rows=[]
for r in csv.DictReader(open('逐题核对-12-21.csv')):
 k=r['task'];f=root/'.work'/k
 raw=json.loads(json.loads(next(f.glob('blind-*.json')).read_text())['answer'])
 part=json.loads((f/'review.json').read_text())['partition']
 cnt=lambda x:sum(len(x.get(t,[])) for t in ('y_plus_witnesses','y_minus_witnesses'))
 x=dict(task=k,ds=r['ds'],raw=cnt(raw),positive=len(part['y_plus_witnesses']),negative=len(part['y_minus_witnesses']),pairs=sum(bool(c.get('sufficient_predicate','').strip() and (c.get('relational_law','').strip() or c.get('necessary_predicate','').strip())) for c in part['must_hold']),z3_conflict=sum('z3_sufficient_violates_law' in c for c in part.get('consistency_conflicts',[])))
 rows.append(x)
 if x['positive']+x['negative']:
  print(k,[(w['target_symbol'],w['input_binding'][:115],w['value_expr'][:95]) for w in part['y_plus_witnesses']+part['y_minus_witnesses']])
  print(json.loads((f/'draft.json').read_text())['code'][:500])
for ds in ['TE','SG']:
 print(ds,{k:(sum(bool(r[k]) for r in rows if r['ds']==ds),sum(r[k] for r in rows if r['ds']==ds)) for k in list(rows[0])[2:]})
with open('见证与约束-12-21.csv','w') as f:
 w=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator='\n')
 w.writeheader();w.writerows(rows)
