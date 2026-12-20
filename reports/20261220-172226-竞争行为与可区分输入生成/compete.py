from family import *
from agent import cf,sys,time
MODELS="""You are an independent adversarial specification modeler. Input contains a complete parameterized Python test. i,j each range 0..3. Infer 4 to 8 DISTINCT plausible competing behaviors of the actual API from the public requirement. They are hypotheses, not known faults. Think of plausible semantic misreadings, erroneous boundary decisions and omitted conditions. Model the observable effect of each over ALL 16 input combinations, including cases where the observation is too weak. Never assume that every competitor can be detected. Do not list test cases or choose a subset.
Return only a JSON object with "valid" (a Boolean formula of i,j for inputs conforming to documented preconditions; True if all), "models" (array of 4-8 objects). Each object has:
"behavior": concrete wrong behavior, brief;
"observable": one specific Boolean fact inspected by the test which a different behavior can change;
"expected": formula predicting that fact for the requirement;
"alternative": formula predicting the SAME fact under this behavior;
"sensitive": formula saying when the assertion or uncaught exception actually distinguishes a change in that fact. True for an unconditionally checked fact, False if unobservable.
Use direct semantic facts, e.g. presence, sign, length property or exact result predicate. Both True and False are possible for a fact. Model dependencies faithfully. Output formulas as STRINGS in restricted Python syntax: only i,j, integers 0..3, Boolean True False, and/or/not, parentheses and simple comparisons == != < <= > >= between i, j or integer. No arithmetic, sets, membership or chained comparisons. Keep formulas compact. Only JSON."""
PICK="""Review the new test family against the public requirement. Which THREE inputs are most useful for a high-quality, diagnostic test suite? Consider mistakes, boundaries, valid inputs and diversity. Use your own judgment. You cannot change this family's code. Return ONLY a JSON array of three distinct [i,j] integer pairs, both indices 0..3."""
FREE="""Review the proposed test family against the requirement. Freely rewrite it into the best three concrete independent Python pytest tests for this requirement; change binding, observations and assertions if useful. Return ONLY a Python module with optional imports and exactly three distinct top-level test_... functions. No parameters, fixtures, decorators, global data, additional top-level helpers, skips or early returns. Helpers or classes go inside the functions. Each must actually call the target. Each test must have exactly ONE assert, as its final statement. No fences."""
def clean(x):return re.sub(r'^\x60{3}(?:py|python|json)?\s*|\s*\x60{3}$','',x.strip())
def typed(t):
 if isinstance(t,ast.Name) and t.id in ['i','j']:return int
 if isinstance(t,ast.Constant):
  if type(t.value)==bool:return bool
  if type(t.value)==int and 0<=t.value<=3:return int
 if isinstance(t,ast.Compare) and len(t.ops)==1 and isinstance(t.ops[0],(ast.Eq,ast.NotEq,ast.Gt,ast.GtE,ast.Lt,ast.LtE)) and typed(t.left)==typed(t.comparators[0])==int:return bool
 if isinstance(t,ast.UnaryOp) and isinstance(t.op,ast.Not) and typed(t.operand)==bool:return bool
 if isinstance(t,ast.BoolOp) and all(typed(x)==bool for x in t.values):return bool
 raise ValueError('only use simple comparisons and Python Boolean connectives')
def tree(s):
 if not isinstance(s,str) or len(s)>800:raise ValueError('short formula strings')
 t=ast.parse(s.strip(),mode='eval').body
 if typed(t)!=bool:raise ValueError('Boolean required')
 return t
def hypotheses(ans):
 j=json.loads(clean(ans));tree(j['valid'])
 if not isinstance(j['models'],list) or not 4<=len(j['models'])<=8:raise ValueError('4 to 8 models')
 for m in j['models']:
  for k in ('behavior','observable'):
   if not isinstance(m[k],str) or not m[k].strip():raise ValueError('need descriptions')
  for k in ('expected','alternative','sensitive'):tree(m[k])
 return j
def pick(ans):
 a=json.loads(clean(ans))
 if not isinstance(a,list) or len(a)!=3 or not all(isinstance(p,list) and len(p)==2 and all(type(x)==int and x in range(4) for x in p) for p in a) or len(set(map(tuple,a)))!=3:raise ValueError('three different pairs')
 return a
def free(ans):
 m=ast.parse(clean(ans));compile(m,'free','exec')
 fs=[t for t in m.body if not isinstance(t,(ast.Import,ast.ImportFrom))]
 if len(fs)!=3 or any(not isinstance(t,ast.FunctionDef) or not t.name.startswith('test_') or t.decorator_list or ast.unparse(t.args) for t in fs) or len({f.name for f in fs})!=3:raise ValueError('exactly three no-argument tests')
 for t in fs:
  t.name='check';t.args=ast.parse('def check(i,j):pass').body[0].args
  t.body.insert(0,ast.parse('_ = (i,j)').body[0])
  parse(ast.unparse(t))
 for x in m.body:
  if isinstance(x,(ast.ImportFrom,ast.Import)):parse(ast.unparse(x)+'\ndef check(i, j):\n assert (i,j)')
 return ast.unparse(ast.parse(clean(ans)))+'\n'
stages={'choice':(PICK,pick),'models':(MODELS,hypotheses),'free':(FREE,free)}
def infer(folder,row,src,role):
 prompt,parser=stages[role]
 return ask(folder,role,prompt,dict(text=row['text'],context=row['context'],family=src),parser)
def worker(d,r,role):
 k=r['key']
 try:
  folder=d/k
  src=parse(json.load(open(folder/'family.json'))['answer'])
  infer(folder,r,src,role);print('ok',k,role,flush=True)
 except Exception as e:print('failed',k,role,type(e).__name__,flush=True)
if __name__=='__main__':
 rows=list(map(json.loads,open(sys.argv[1])));d=Path(sys.argv[2]);sent=set();deadline=time.time()+1000
 with cf.ThreadPoolExecutor(int(sys.argv[3])) as pool:
  while len(sent)<len(rows):
   for row in rows:
    k=row['key']
    if k not in sent and (d/k/'family.json').exists():
     for role in stages:pool.submit(worker,d,row,role)
     sent.add(k)
   if time.time()>deadline or (d/'done').exists():break
   time.sleep(4)
