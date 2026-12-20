"""No outcome data: diagnostics on frozen public tests and texts."""
import ast,csv,json,re,collections,hashlib
from pathlib import Path as P
def read(f):return json.loads(P(f).read_text())
def save(f,v):
 with open(f+'-12-21.csv','w') as h:
  w=csv.DictWriter(h,list(v[0]),lineterminator='\n');w.writeheader();w.writerows(v)
def rows(f):return list(csv.DictReader(open(f+'-12-21.csv')))
def excname(x):return 'OSError' if x=='IOError' else x
def exceptions():
 verdict={(v['task'],int(v['line'])):v for v in rows('逐条件复核')};out=[];seen=set()
 for k,r in read('te.json').items():
  sections={v.splitlines()[0].split(':')[-1].strip():v for v in r['text'].split('Function/Method:')[1:]}
  fs={n.name:n for n in ast.walk(ast.parse(r['code'])) if isinstance(n,ast.FunctionDef)}
  for j,item in enumerate(r['ids'],1):
   fn=fs[item.split('[')[0].split('::')[-1]]
   for n in ast.walk(fn):
    if not isinstance(n,ast.With):continue
    ctx=n.items[0].context_expr
    if not isinstance(ctx,ast.Call) or ast.unparse(ctx.func)!='pytest.raises':continue
    t=ctx.args[0];ex={excname(ast.unparse(x).split('.')[-1]) for x in (t.elts if isinstance(t,ast.Tuple) else [t])}
    body=n.body[0].value;assert isinstance(body,ast.Call)
    name=ast.unparse(body.func);section=sections.get(name) or sections.get(name.split('.')[-1]);assert section,name
    listed={excname(x) for x in re.findall(r'\b([A-Z][A-Za-z0-9_]*(?:Error|Exception))\b',section)}
    d=verdict[k,n.lineno];seen.add((k,n.lineno))
    out.append(dict(task=k,idx=j,line=n.lineno,callee=name,allowed=' '.join(sorted(ex)),mentioned=' '.join(sorted(listed)),name_flag=int(not ex&listed),condition_flag=int(d['status']=='unknown'),reason=d['reason']))
 assert seen==set(verdict)
 save('异常判定',out)
def sg():
 out=[];info=[]
 for g in map(json.loads,open('SG遮蔽探针-12-21.jsonl')):
  for k,a in g['results']['0'].items():
   b=g['results']['1'][k];c=b['calls']
   out.append(dict(task=k,candidate=b['candidate'],plain=a['events'][0]['chain'][0][1] if a['events'] else 'none',phase=a['phase'],completed=int(b['completed']),received=b['received'],stops=sum(v['kind']=='absent_target_stop' for v in c),real=sum(v['kind']=='real_candidate_entry' for v in c),other=b['events'][0]['chain'][0][1] if b['events'] else '',zero=int(b['completed'] and not c and not b['events']),localizable=int(any(v['phase']=='check' and v['chain'][0][0] != 'AttributeError' for v in b['events']))))
   for name in sorted(set().union(*(set(v.get('kwargs',{})) for v in c))):
    present=[v['kwargs'][name] for v in c if name in v.get('kwargs',{})]
    info.append(dict(task=k,arg=name,present=len(present),omitted=len(c)-len(present),values=json.dumps(present),types=' '.join(sorted(set(type(v).__name__ for v in present)))))
 assert set(read('suites.json'))=={r['task'] for r in out}
 save('遮蔽判定',out);save('实参变化',info)
def freedom():
 flags=[];checks=[];trials=[]
 for k,r in read('te.json').items():
  text=r['text']
  free=re.findall(r'\b(?:unordered|any order|arbitrary order|order (?:does not matter|is not specified|may vary)|tolerance|in any sequence|unspecified order|regardless of order|between 0 and 1)\b',text,re.I)
  t=ast.parse(r['code']);order=0;match=0
  for n in ast.walk(t):
   if isinstance(n,ast.Call) and ast.unparse(n.func)=='pytest.raises':
    match+=int(any(a.arg=='match' for a in n.keywords))
   if not isinstance(n,ast.Assert):continue
   a=n.test
   if not isinstance(a,ast.Compare) or len(a.ops)!=1 or not isinstance(a.ops[0],ast.Eq):continue
   try:v=ast.literal_eval(a.comparators[0])
   except Exception:continue
   if isinstance(v,(list,tuple)) and len(v)>1:order+=1
   if type(v)==str and ',' in v and re.fullmatch(r'[\d.,-]+',v):
    alt=','.join(v.split(',')[::-1])
    trials.append(dict(task=k,line=n.lineno,original=v,reordered=alt,quoted_anchor=int(v in text),explicit_permutation=int(bool(free)),assert_reject=int(v!=alt),verdict='unknown' if not (v in text and free) else 'review'))
  flags.append(dict(task=k,order_candidates=order,message_regex=match,permission='|'.join(free)))
 save('自由度扫描',flags);save('顺序扰动',trials)
 for w in read('prior_witness.json'):
  k=w['task'];r=read('te.json')[k];d=r['text'];v=next(iter(w['observations'].values()))
  # Necessary conditions only. No converse inference.
  status='unknown';reason='no independent positive evidence'
  if 'valid email format' in d and isinstance(v,list) and any('@' not in item for item in v):
   status='reject';reason='a validated address requires @'
  if 'strftime' in d and 'time buckets' in d:
   n=next(n for n in ast.walk(ast.parse(r['code'])) if isinstance(n,ast.Assert) and n.lineno==w['line'])
   fmt=ast.literal_eval(n.test.left.args[0])
   if fmt in ['%Y.%m.%d-%H','%Y.%m.%d'] and v and not re.fullmatch(r'\d{4}\.\d{2}\.\d{2}(-\d{2})?(,\d{4}\.\d{2}\.\d{2}(-\d{2})?)*',v):
    status='reject';reason='not a formatted timestamp sequence'
  checks.append(dict(task=k,line=w['line'],observations=json.dumps(v),status=status,reason=reason))
 save('旧见证三值复核',checks)
if __name__=='__main__':exceptions();sg();freedom()
