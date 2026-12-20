from prepare import *
import collections,hashlib
def ensure(v,msg):
 if not v:raise ValueError(msg)
def canonical(n):return ast.dump(n,include_attributes=False)
def guard(code,result,r):
 orig=ast.parse(code);tree=ast.parse(result);compile(tree,'suite','exec')
 def nodes(t,cls):return [a for a in ast.walk(t) if isinstance(a,cls)]
 def funcs(t):return {a.name:a for a in nodes(t,ast.FunctionDef)}
 def fields(t):return [(n.name,canonical(n.args),[canonical(d) for d in n.decorator_list]) for n in nodes(t,ast.FunctionDef)]
 ensure(fields(orig)==fields(tree),'functions / parameters changed')
 def control(t):return [canonical(a) for a in nodes(t,(ast.Import,ast.ImportFrom,ast.Return,ast.Yield,ast.YieldFrom,ast.Raise,ast.ExceptHandler,ast.Break,ast.Continue))]
 ensure(control(orig)==control(tree),'unapproved control change')
 if 'entry' in r:
  ensure(canonical(funcs(orig)['build_cases'])==canonical(funcs(tree)['build_cases']),'generator changed')
  for a in orig.body:
   if not isinstance(a,ast.FunctionDef):ensure(any(canonical(a)==canonical(b) for b in tree.body),'module setup changed')
 def target_names(t):
  names={a.name.split('.')[-1] for n in nodes(t,ast.ImportFrom) for a in n.names}
  names.update(re.findall(r'def +(\w+)\(',r['text']))
  return names|{'target'}
 names=target_names(orig)
 def calls(n):return collections.Counter(canonical(a) for a in nodes(n,ast.Call) if ast.unparse(a.func).split('.')[-1] in names)
 def has(n):return any(isinstance(a,(ast.Assert,ast.Raise)) or (isinstance(a,ast.Call) and ('assert' in ast.unparse(a.func) or 'raises' in ast.unparse(a.func))) for a in ast.walk(n))
 for k,n in funcs(orig).items():
  change=funcs(tree)[k]
  ensure(not has(n) or has(change),'all checks removed')
  ensure(not (calls(n)-calls(change)),'target invocation lost')
  ensure([canonical(a.iter) for a in nodes(n,ast.For)]==[canonical(a.iter) for a in nodes(change,ast.For)],'loop input changed')
  ensure([canonical(a.test) for a in nodes(n,ast.If)]==[canonical(a.test) for a in nodes(change,ast.If)],'branch changed')
  def setup(t):
   return [canonical(a) for a in nodes(t,(ast.Assign,ast.AnnAssign,ast.AugAssign)) if not re.search(r'\b(expected\w*|want\w*)\b',ast.unparse(a).split('=')[0],re.I)]
  ensure(not (collections.Counter(setup(n))-collections.Counter(setup(change))),'setup/input changed')
 for a in nodes(tree,ast.Assert):
  ensure(not isinstance(a.test,ast.Constant),'constant assertion')
 def bans(t):return collections.Counter(ast.unparse(a.func) for a in nodes(t,ast.Call) if re.search(r'(^|\.)(eval|exec|open|system|skip|xfail|__import__|popen|unlink|rmtree|compile|run|socket|requests|subprocess|environ|exit|breakpoint)($|\.)',ast.unparse(a.func)))
 ensure(not (bans(tree)-bans(orig)),'unsafe call')
def apply(r,answer):
 code=r['code']
 try:
  edits=parse(answer);ensure(type(edits)==list,'invalid edits')
  lines=code.splitlines();pos=len(lines)+1
  for i,j,s in sorted(edits,reverse=True):
   ensure(1<=i<=j<pos and type(s)==str,'overlap')
   lines[i-1:j]=s.splitlines();pos=i
  result='\n'.join(lines)+'\n'
  guard(code,result,r)
  if canonical(ast.parse(result))==canonical(ast.parse(code)):return code,'unchanged'
  return result,'changed'
 except Exception as e:return code,'fallback '+type(e).__name__+' '+str(e)[:110]
def build(s,cache=None):
 pool={};logs={}
 for k,r in db.items():
  if ('__' in k)!=(s=='SG'):continue
  if s=='Extra' and not (P('.calls')/k/'hidden_alignment.json').exists() and cache is None:continue
  vals=cache[k] if cache is not None else {p.stem:load(p) for p in sorted((P('.calls')/k).glob('*.json')) if (p.stem.startswith('hidden') or p.stem.startswith('Blind'))==(s=='Extra')}
  logs[k]=vals
  if s=='Extra' and not vals['hidden_alignment']['feedback']:continue
  q=dict(variants={'Original':r['code']},status={})
  if s!='SG':q['ids']=r['ids']
  else:q['n']=meta(k,r)['n']
  for a in (['BlindList','BlindFormal'] if s=='Extra' else ['Self','Checklist','Formal']):
   if a=='Formal' and not vals['alignment']['feedback']:
    q['variants'][a]=q['variants']['Checklist'];q['status'][a]='shared';continue
   q['variants'][a],q['status'][a]=apply(r,vals[a]['answer'])
  pool[k]=q
 return pool,logs
if __name__=='__main__':
 s=sys.argv[1]
 p,logs=build(s)
 dump(s+'-suites.json',p);dump(s+'-calls.json',logs)
 for k,q in p.items():print(k,q['status'])
 with open(s+'冻结-12-21.txt','w') as h:
  print('#',time.strftime('%F %T %z'),file=h)
  for f in [s+'-suites.json',s+'-calls.json','freeze.py','inputs.json','rewrite.py','prepare.py','align.py']:
   print(hashlib.sha256(P(f).read_bytes()).hexdigest(),f,sep='  ',file=h)
