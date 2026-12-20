"""From work2 root, run python3 diagnostics/.../逐例复算.py. No model calls."""
from pathlib import Path as P
import json, csv, re, ast, hashlib, math
from collections import Counter,defaultdict
D=P(__file__).resolve().parent
T=P('benchmarks/testexplora-local')
def data(pattern):
 f,=P('diagnostics').glob(pattern)
 print(f.name,hashlib.sha256(f.read_bytes()).hexdigest())
 return list(csv.DictReader(f.open(encoding='utf-8-sig')))
def write(name,rows):
 with (D/(name+'-12-20.csv')).open('w') as f:
  w=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator='\n')
  w.writeheader();w.writerows(rows)
def group(rows,field):
 z=defaultdict(list)
 for a in rows:z[a[field]].append(a)
 return z
def stat(rows,field):
 for k,g in group(rows,field).items():print(field,k,len(g),len(group(g,'repo')),Counter(a['repo'] for a in g).most_common(4))
def sub(rows,name,fn):
 a=[r for r in rows if fn(r)]
 print(name,len(a),len(group(a,'repo')),Counter(i['repo'] for i in a).most_common(5))
 return a
s=data('20261220-020255*/直出全量*.csv')
p={r['规格']:r for r in data('20261220-014859*/逐规格配对*.csv')}
u={r['id']:r for r in data('20261214-103831*/逐题核验.csv')}
logs={r['key']:r for r in data('20261220-020255*/执行线索*.csv')}
print(len(s),len(logs),len(p),len(u),list(u.keys()-p.keys())[:1],list(p.keys()-logs.keys())[:1])
assert len(s)==len(logs)==291 and len(p)==100 and len(u)==100 and u.keys()<=p.keys()<=logs.keys()
S=[]
for a in s:
 k=a['instance']+'_'+a['spec']; b=p.get(k,{}); c=u.get(k,{})
 status=next((t for t in ['sound','miss','fp'] if int(a[t])),'control')
 assert a[status]=='1' and (a['gold_kind']=='passed')==(status!='fp')
 S.append(dict(id=k,repo=k.split('.')[0],result=status,hit=a['hit'],cross=a['control'],gold=a['gold_kind'],mutant=a['mutant_kind'],cmd_ok=logs[k]['success'],lite=b.get('直出',''),hint=b.get('首要线索',''),disamb=b.get('消歧',''),visible=b.get('可见达标',''),diverge=b.get('分歧',''),lite_hit=b.get('直出覆盖',''),leaf=c.get('mentions_leaf',''),note=c.get('note','')))
write('逐规格',S);stat(S,'result')
L=[a for a in S if a['lite']]
assert len(L)==100
for k,g in group(L,'hint').items():
 print(k,len(g),Counter(a['leaf'] for a in g),Counter(a['result'] for a in g),Counter(a['visible'] for a in g),Counter(a['diverge'] for a in g),Counter(a['lite_hit'] for a in g))
for name,fn in [('入口且有分歧',lambda r:r['hint']=='入口' and r['diverge']=='1'),('两轮过正确版',lambda r:r['lite'] in ('-','S','C') and r['result']!='fp'),('有分歧',lambda r:r['diverge']=='1')]:
 g=sub(L,name,fn);print(Counter((r['lite'],r['disamb']) for r in g),Counter((r['lite']=='S',r['result']=='sound') for r in g))
for name,fn in [('全覆盖正确过',lambda r:r['hit']=='1.0' and r['result']!='fp'),('全覆盖漏检',lambda r:r['hit']=='1.0' and r['result']=='miss'),('本地运行成功',lambda r:r['cmd_ok']=='1')]:
 g=sub(S,name,fn);print(Counter(r['result'] for r in g))
A={a['task']:a for a in data('20261220-140514*/任务明细*.csv')}
X=json.load((T/'lite517/merged.json').open())
assert len(A)==len(X)==517
R=[];G=[];F=[]
for r in X:
 k=r['task'];a=A[k];s=r.get('score',{}); h=s.get('head',{});b=s.get('base',{})
 assert h.keys()==b.keys() and len(h)==int(a['cases'])
 assert a['repo']==r['repo'] and a['pr']==str(r['pr'])
 meta=T/'out'/k
 doc=(meta/'prompt.txt').read_text().split('## Documentation')[-1].split('## Requirements for the generated unit tests')[0]
 silent=int(not re.search(r'rais(?:e|es|ing|ed)\b|\w*(?:error|exception)s?\b|\bthrows?\b',doc,re.I))
 funcs=defaultdict(list)
 if h:
  assert hashlib.sha256((T/r['path']).read_bytes()).hexdigest()==a['sha']
  src=next((d/'test_generated.py') for d in [T/P(r['path']).parent,T/r.get('logs',r['path']),meta] if (d/'test_generated.py').is_file() and hashlib.sha256((d/'test_generated.py').read_bytes()).hexdigest()==a['test_sha'])
  for f in ast.walk(ast.parse(src.read_bytes())):
   if isinstance(f,(ast.FunctionDef,ast.AsyncFunctionDef)) and f.name.startswith('test'):
    funcs[f.name].append(int(any(isinstance(t,ast.Call) and isinstance(t.func,ast.Attribute) and isinstance(t.func.value,ast.Name) and t.func.value.id=='pytest' and t.func.attr=='raises' for t in ast.walk(f))))
 groups=defaultdict(Counter)
 for t,v in h.items():groups[t.split('[',1)[0]][b[t][0]+v[0]]+=1
 c=sum(groups.values(),Counter())
 assert c['fp']==int(a['f2p_cases']) and c['pp']+c['fp']==int(a['passed'])
 def lines(n):return set(map(tuple,s.get(n,[])))
 e,m,y=map(lines,('entry','change','hits'))
 err=int(a['errors']);sk=int(a['skipped'])
 row=dict(task=k,repo=r['repo'],pr=r['pr'],n=len(h),pp=c['pp'],fp=c['fp'],ff=c['ff'],pf=c['pf'],err=err,skip=sk,entry=len(e),entered=len(e&y),changed=len(m),hit=len(m&y),silent=silent,source=r['source'],replay=a['replay'],no_docs=a['no_docs'])
 row.update(clean=int(bool(h) and not (c['ff']+c['pf']+err)),mixed=0,unknown_fn=0)
 for t,v in groups.items():
  x=funcs[t.split('::')[-1]]
  raises=x[0] if len(x)==1 else -1
  row['unknown_fn']+=int(raises<0)
  mix=int(bool(v['pp'] and v['fp']));row['mixed']+=mix
  G.append(dict(task=k,repo=r['repo'],pr=r['pr'],fn=t,raises=raises,silent=silent,mixed=mix,**{q:v[q] for q in ['pp','fp','ff','pf']}))
 R.append(row)
write('逐函数',G)
by=group(G,'task')
for r in R:
 g=by[r['task']]
 for mode in ['conservative','allraises']:
  drop=[t for t in g if t['raises']==1 and (t['silent'] or mode=='allraises')]
  keep=[t for t in g if t not in drop]
  f=sum(t['fp'] for t in keep);bad=sum(t['ff']+t['pf'] for t in keep)
  lost=sum(t['ff']+t['pf']+t['pp']+t['fp'] for t in drop)
  good=lambda t:not(t['ff']+t['pf'])
  n=len(keep); denom=math.comb(len(g),n)
  expectation=(math.comb(sum(good(t) for t in g),n)-math.comb(sum(good(t) and not t['fp'] for t in g),n))/denom
  randf=1-math.comb(sum(not t['fp'] for t in g),n)/denom
  r.update({mode+'_drop':len(drop),mode+'_cases_removed':lost,mode+'_fp':f,mode+'_bad':bad,mode+'_random_joint':round(expectation,8),mode+'_random_det':round(randf,8)})
write('逐任务',R)
print('case matrix',*[sum(r[q] for r in R) for q in ('pp','fp','ff','pf','unknown_fn')])
E=sub(R,'配对无错无跳',lambda r:r['n'] and not(r['err'] or r['skip']))
for z in [R,E]:
 for mode in ['conservative','allraises']:
  g=sub(z,mode,lambda r:r[mode+'_drop'])
  print('removed, retained fp, originally fp, bad removed',sum(r[mode+'_cases_removed'] for r in g),sum(r[mode+'_fp'] for r in g),sum(r['fp'] for r in g),sum(r['ff']+r['pf']-r[mode+'_bad'] for r in g))
  print('joint before after',Counter((int(r['clean'] and r['fp']>0),int(r[mode+'_fp']>0 and not (r[mode+'_bad'] or r['err']))) for r in g))
  print('det before after',Counter((r['fp']>0,r[mode+'_fp']>0) for r in g),'random joint/det',sum(r[mode+'_random_joint'] for r in g),sum(r[mode+'_random_det'] for r in g))
  if z is E:print('joint gain or lost detection',[(r['task'],r['repo'],r[mode+'_fp']) for r in g if r['fp'] and (not r[mode+'_fp'] or (not r['clean'] and not r[mode+'_bad']))])
g=sub(G,'同函数有双过和翻转',lambda a:a['mixed']);print(len(group(g,'task')),len(set((a['repo'],a['pr']) for a in g)))
g=sub(G,'同函数至少两个Head通过',lambda a:a['pp']+a['fp']>=2);print(len(group(g,'task')))
sub(G,'至少两个Head通过且翻转',lambda a:a['pp']+a['fp']>=2 and a['fp'])
for label,fn in [('改变行全覆盖',lambda a:a['changed'] and a['changed']==a['hit']),('入口全覆盖',lambda a:a['entry'] and a['entry']==a['entered']),('配对',lambda a:a['n'])]:
 g=sub(R,label,fn);print(Counter((a['clean'],a['fp']>0) for a in g))
 g=sub(g,'干净但无翻转',lambda a:a['clean'] and not a['fp'])
for k,rows in group(R,'repo').items():
 F.append(dict(repo=k,n=len(rows),paired=sum(bool(a['n']) for a in rows),mixed=sum(bool(a['mixed']) for a in rows),det=sum(bool(a['fp']) for a in rows),clean=sum(a['clean'] for a in rows),joint=sum(bool(a['fp'] and a['clean']) for a in rows)))
write('真实修复分项目',F)
