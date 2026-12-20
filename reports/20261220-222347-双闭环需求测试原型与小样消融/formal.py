from ground import *
import z3,threading
lock=threading.Lock()
def canon(v):return json.dumps(v,sort_keys=True,allow_nan=False)
def uniq(v):return list({canon(x):x for x in v}.values())
def solve(rows):
 with lock:
  t=time.monotonic()
  x,y=z3.Ints('scenario observation')
  domain=[];h0=[];h1=[];values=[];out=[]
  for c in rows:
   i=c['i'];v=uniq([c['a'],c['b'],c['bad']]);values.append(v)
   if c['kind']=='unknown':continue
   domain.append(z3.And(x==i,y>=0,y<len(v)))
   left=z3.And(x==i,y==0);right=z3.And(x==i,y==int(canon(c['b'])!=canon(c['a'])))
   if c['kind']=='free':left=right=z3.Or(left,right)
   h0.append(left);h1.append(right)
  s=z3.Optimize();s.add(z3.Or(*domain),z3.Xor(z3.Or(*h0),z3.Or(*h1)))
  s.minimize(x);s.minimize(y)
  while True:
   check=s.check()
   if check==z3.unsat:break
   assert check==z3.sat
   m=s.model();i=m[x].as_long();j=m[y].as_long()
   c=rows[i];out.append(dict(i=i,observation=values[i][j],question=f"Under {c['condition']}, is only A, only B, or either allowed? Cite the governing passage.",a=c['a'],b=c['b'],why=c['why']))
   s.add(x!=i)
  return dict(witness=out,ms=round((time.monotonic()-t)*1000,2),remaining='UNSAT')
def predicate(s):
 s=re.sub(r'^\x60{3}(?:py|python)?\s*|\s*\x60{3}$','',s.strip())
 m=ast.parse(s)
 if len(m.body)!=1 or any(isinstance(n,(ast.Import,ast.ImportFrom,ast.ClassDef)) for n in ast.walk(m)):raise ValueError('return accept only')
 parse('def observe(i): return i\n'+s)
 return ast.unparse(m)
def base(src):return ast.unparse(next(n for n in ast.parse(src).body if isinstance(n,ast.FunctionDef) and n.name=='accept'))
def judge(k,r,f,w,extra=None):
 def check(ans):
  a=decode(ans)
  if sorted(v['i'] for v in a)!=sorted(v['i'] for v in w):raise ValueError('missing witness id')
  for v in a:
   if v['allow'] not in ['a','b','both','unresolved'] or not isinstance(v['quote'],str):raise ValueError('invalid ruling')
   if len(v['quote'].strip())<6 or not any(v['quote'] in text for text in r.values()):v['allow']='unresolved'
  return a
 return ask(Path('.work')/k,f+'judge'+('2' if extra else ''),"""Resolve each ambiguity independently of the proposed tests. Use only public evidence provided. JSON array, one object per question: {"i":0,"allow":"a|b|both|unresolved","quote":"exact contiguous literal source substring","reason":"brief justification"}. Only choose a or b when the quote actually rules the other out, both for explicit free variation. If uncertain use unresolved. Counterexamples from simulations are hints only, never evidence.""",dict(r,questions=w,recheck=extra),check)
def positive(c,decision,outer):
 if c['kind']=='unknown':return []
 if c['kind']=='free':return uniq([c['a'],c['b']])
 if c['kind']=='dispute' and outer:
  if decision in ('a','b'):return [c[decision]]
  return uniq([c['a'],c['b']])
 return [c['a']]
def plans(k,r,fix):
 f='fix' if fix else ''
 src=parse(raw(k,'groundfix' if fix else 'draft'))
 rows=parse_cells(raw(k,'fixedcells' if fix else 'cells'))
 q=solve(rows);w=q['witness'][:3]
 rulings=judge(k,r,f,w) if w else []
 verdict={a['i']:a['allow'] for a in rulings}
 outer=base(src)
 if w:
  outer=ask(Path('.work')/k,f+'outer',"""Return only a pure Python function def accept(i, y): taking an observation, returning bool using builtins alone. Revise predicate only where the disputed scenarios need changes. Preserve other cases. Accept legitimate alternatives including BOTH when unresolved. Reject explicitly refuted alternatives. Use general properties justified by evidence. No imports or explanation.""",dict(r,src=src,questions=w,decisions=rulings),predicate)
 dump(Path('.work')/k/(f+'plan.json'),dict(src=src,rows=rows,formal=q,rulings=rulings,outer=outer))
def run(k,r):
 plans(k,r,False)
 if needs(k):plans(k,r,True)
if __name__=='__main__':launch(run)
