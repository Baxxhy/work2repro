"""Structural compatibility only. Never import or run historical suites."""
import json,ast,csv
from pathlib import Path as P
from blindcourt.referee import _extract_test_fingerprints
from blindcourt.causal import _SANDBOX_RUNNER
from collections import Counter
def load(p):return json.load(p.open())
src={}
for g in ('20261220-231451-*/SG_*[a-z].json','20261220-231451-*/TE_suites.json','20261221-002618-*/suites.json'):
 for p in P('..').glob(g):src.update(load(p))
rows=[];te=[]
fixture=next(f for f in ast.parse(_SANDBOX_RUNNER).body if getattr(f,'name','')=='_make_fixtures')
known={v.value for v in ast.walk(fixture) if isinstance(v,ast.Constant) and isinstance(v.value,str)}
known.discard('bc-fix-')
assert known=={'tmp_path','tmpdir','monkeypatch','capsys','capfd','caplog'}
for k,repo in load(P('抽样-12-21.json')).items():
 item=src[k];code=item['code'];sg='__' in k
 fns={n.name:n for n in ast.parse(code).body if isinstance(n,ast.FunctionDef)}
 needed={}
 for name,f in fns.items():
  a=f.args;pos=a.posonlyargs+a.args
  needed[name]={v.arg for v in pos[:len(pos)-len(a.defaults)]}|{v.arg for v,d in zip(a.kwonlyargs,a.kw_defaults) if d is None}
 counts=Counter()
 if not sg:
  for j,v in enumerate(item['ids']):
   n=v.split('[',1)[0].split('::')[-1];names=needed[n]
   group='unsupported' if names-known else 'named' if names else 'zero'
   te.append(dict(task=k,index=j+1,group=group,required='|'.join(sorted(names))))
   counts[group]+=1
 rows.append(dict(task=k,repo=repo,guard_recognizes=int(bool(_extract_test_fingerprints(code))),factory=int(sg and 'check_case' in fns and 'build_cases' in fns),zero=counts['zero'],named=counts['named'],unsupported=counts['unsupported']))
hist=load(next(P('..').glob('20261220-231451-*/TE历史-12-20.json')))
dec=load(next(P('..').glob('20261220-231451-*/TE决策-12-20.json')))
for r in te:
 k=r['task'];assert src[k]['ids']==dec[k]['ids']
 r['previous']=hist[k][r['index']-1]
for data,name in [(rows,'逐题接口'),(te,'参数核对')]:
 with open(name+'-12-21.csv','w') as f:
  w=csv.DictWriter(f,fieldnames=list(data[0]),lineterminator='\n');w.writeheader();w.writerows(data)
print('sg guard',sum(r['guard_recognizes'] for r in rows if r['factory']),sum(r['factory'] for r in rows))
for g in ('unsupported','named','zero'):
 sub=[r for r in te if r['group']==g]
 print(g,len(sub),len(set(r['task'] for r in sub)),Counter(r['previous'] for r in sub))
