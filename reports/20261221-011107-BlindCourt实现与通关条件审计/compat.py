"""Static compatibility audit. Uses only suite source and pytest node names."""
import ast,csv,json,hashlib
from pathlib import Path as P
def read(path):return json.load(path.open())
db=read(P('抽样-12-21.json'))
src={}
for glob in ('20261220-231451-*/SG_*[a-z].json','20261220-231451-*/TE_suites.json','20261221-002618-*/suites.json'):
 for path in P('..').glob(glob):
  src.update(read(path))
def fields(row):
 k,repo=row
 item=src[k];code=item['code'];tree=ast.parse(code)
 fns={n.name:n for n in tree.body if isinstance(n,ast.FunctionDef)}
 funcs={k:v for k,v in fns.items() if k.startswith('test_')}
 ids=item['ids'] if '__' not in k else []
 def needs_param(node):
  a=node.args
  return len(a.args)+len(a.posonlyargs)>len(a.defaults) or any(v is None for v in a.kw_defaults)
 req={n for n,v in funcs.items() if needs_param(v)}
 names=[i.split('[',1)[0].split('::')[-1] for i in ids]
 assert set(names)<=set(funcs)
 return dict(key=k,repo=repo,sha256=hashlib.sha256(code.encode()).hexdigest(),factory=int('check_case' in fns and 'build_cases' in fns),test_functions=len(funcs),requires_arguments=len(req),te_items=len(ids),items_with_required_parameters=sum(i in req for i in names))
rows=list(map(fields,db.items()))
with open('接口核查-12-21.csv','w') as f:
 w=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator='\n');w.writeheader();w.writerows(rows)
for g in [True,False]:
 a=[r for r in rows if ('__' in r['key'])==g]
 print('SG' if g else 'TE',len(a),len(set(r['repo'] for r in a)),{k:sum(r[k] for r in a) for k in list(a[0])[3:]},'tasks_with_params',sum(r['requires_arguments']>0 for r in a))
