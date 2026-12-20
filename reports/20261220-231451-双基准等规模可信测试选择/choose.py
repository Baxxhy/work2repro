from judge import *
from protocol import protocol
import z3,collections,itertools,time
def choose(cards,k,method):
 n=len(cards);eligible=[i for i,c in enumerate(cards) if c['valid'] or method=='NoProtocol']
 if len(eligible)<k:return []
 z=z3.Optimize();xs=[z3.Bool('pick'+str(i)) for i in range(n)]
 z.add(z3.PbEq([(x,1) for x in xs],k))
 for i in set(range(n))-set(eligible):z.add(z3.Not(xs[i]))
 union=set().union(*(set(c['cover']) for c in cards))
 if method!='NoCover' and union:z.maximize(z3.Sum([z3.If(z3.Or([xs[i] for i,c in enumerate(cards) if j in c['cover']]),1,0) for j in union]))
 if method!='NoRisk':z.minimize(z3.Sum([z3.If(x,c['risk'],0) for x,c in zip(xs,cards)]))
 z.maximize(z3.Sum([z3.If(x,2**(n-i),0) for i,x in enumerate(xs)]))
 assert z.check()==z3.sat
 model=z.model()
 sel=[i for i,x in enumerate(xs) if z3.is_true(model.eval(x))]
 def obj(inds):return (len(set().union(*(set(cards[i]['cover']) for i in inds))) if method!='NoCover' else 0,-sum(cards[i]['risk'] for i in inds) if method!='NoRisk' else 0,tuple(-i for i in inds))
 assert tuple(sel)==max(itertools.combinations(eligible,k),key=obj)
 return [i+1 for i in sel]
def options(cards):
 return {str(k):{a:choose(cards,k,a) for a in ['Formal','NoProtocol','NoCover','NoRisk']} for k in [1,3]}
def generate(db,prefix):
 sig=read('TE签名-12-20.json') if prefix=='TE' else {}
 out={};evidence={};stats=collections.Counter()
 for key,v in db.items():
  folder=P('.jobs')/key;ns=v['ids'];n=len(ns)
  a=decode(read(folder/'review.json')['answer'])
  extra=(folder/'converted.json').exists()
  e=read(folder/'converted.json') if extra else decode(read(folder/'evidence.json')['answer'])
  evidence[key]={s:read(folder/(s+'.json')) for s in ['review','extra' if extra else 'evidence']}
  for s in folder.glob('*.retry'):evidence[key][s.name]=read(s)
  prot=protocol(v,sig.get(key))
  checks=atoms(v['code']);valid={j+1:x for j,x in enumerate(e['clauses']) if isinstance(x,str) and 6<=len(x)<=140 and x in v['text']}
  stats['cited']+=len(e['clauses']);stats['verified']+=len(valid)
  cards=[]
  assert len(e['cases'])==n
  for (i,cv,grades),p in zip(e['cases'],prot):
   assert 1<=i<=n and i==len(cards)+1
   ok=all(state in ['ok','?'] for _,state in p)
   coverage=sorted({valid[j] for j in cv if j in valid})
   lines={}
   for l,t in grades:
    if 1<=l<=len(v['code'].splitlines()) and t in [1,2,3]:
     if t==1 and not coverage:t=2
     lines[l]=max(lines.get(l,0),t)
   if not lines:lines={0:3}
   if 1 not in lines.values():coverage=[]
   cards.append(dict(i=i,valid=ok,protocol=p,cover=coverage,risk=sum({1:0,2:1,3:3}[t] for t in lines.values()),grades=lines))
   stats['invalid']+=not ok;stats['checked']+=any(s!='?' for _,s in p);stats['cases']+=1
  selected=options(cards)
  for k,b in selected.items():b.update(First=list(range(1,int(k)+1)),Review=sorted(a[:int(k)]))
  out[key]=dict(repo=v['repo'],code_hash=sha(v['code']),text_hash=sha(v['text']),ids=ns,clauses=valid,cards=cards,selected=selected,atoms=checks)
  print(key,n,flush=True)
 print(stats)
 dump(prefix+'决策-12-20.json',out);dump(prefix+'标注-12-20.json',evidence)
if __name__=='__main__':
 if sys.argv[1]=='TE':generate(read('.te'),'TE')
 else:generate(read('.sgselected'),'SG')
