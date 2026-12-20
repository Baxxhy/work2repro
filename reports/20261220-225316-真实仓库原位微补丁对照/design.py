import json,ast,re,sys,concurrent.futures as cf
from pathlib import Path
from agent import ask,dump
def read(f):return json.loads(Path(f).read_text())
def context(k):
 g=k.rsplit('_',1)[0];r=read('需求-12-20.json')[k]
 t=read('局部范围-12-20.json')[g]
 if 'pipeline' in g:return dict(r,file='pydantic/experimental/pipeline.py',target='datetime_tz_aware',owner='_Pipeline',args='self',public=read('时间接口-12-20.json'),methods=read('遮蔽探针-12-20.json')[g]['signatures']['methods'])
 if 'arguments_schema' in g:return dict(r,file='pydantic/experimental/arguments_schema.py',target='generate_arguments_schema',owner='',args='func, schema_type="arguments-v3", parameters_callback=None, config=None',public=read('公开签名-12-20.json')['pydantic.experimental.arguments_schema'])
 f='pydantic/fields.py'
 return dict(r,file=f,target='computed_field',owner='',args=t[f]['computed_field']['args'],public={**t[f],**t['pydantic/_internal/_decorators.py']})
worlds=['p1','p2','n1','n2']
GEN="""Act as a black-box implementation synthesizer. Return ONLY a Python function def candidate(): with no parameters. Its BODY will be inserted into the indicated real Pydantic v2 file as the body of the named API, with the actual parameters from args already in scope. Do NOT redefine that API. Use a local constant WORLD (provided by compiler, never assign it) whose string is one of 'p1','p2','n1','n2'. Write a shared, functioning minimal implementation, with conditionals on WORLD, aiming at 5-20 lines after specialization. Document four choices in one short docstring. p1 and p2 must both honor the full given obligation, varying a genuinely unspecified detail or equivalent implementation strategy. n1 and n2 each intentionally violate a DIFFERENT central aspect, via plausible local semantic faults, NOT artificial crashes. Keep all other behavior as correct as possible. Use real framework objects; directly import any required helpers locally using absolute module paths. Metadata is informative, not source. Avoid depending on private helpers that might not exist in the masked environment. No function body/source access, mocks, I/O, test special cases, introspection except inspect.signature on argument functions, getdoc, isfunction, inspect.Parameter, and public descriptors. Never refer to candidate or tests. Only the single function. No text outside it."""
class Substitute(ast.NodeTransformer):
 def __init__(self,w):self.w=w
 def visit_Name(self,n):
  if n.id=='WORLD':
   assert isinstance(n.ctx,ast.Load)
   return ast.Constant(self.w)
  return n
def parse(s):
 s=re.sub(r'^\x60{3}(?:python|py)?\s*|\s*\x60{3}$','',s.strip())
 m=ast.parse(s)
 if len(m.body)!=1 or not isinstance(m.body[0],ast.FunctionDef) or m.body[0].name!='candidate':raise ValueError('only def candidate()')
 for n in ast.walk(m):
  mods=[a.name for a in n.names] if isinstance(n,ast.Import) else [n.module or ''] if isinstance(n,ast.ImportFrom) else []
  if any(x.split('.')[0] not in 'pydantic pydantic_core inspect typing types annotated_types functools dataclasses datetime typing_extensions textwrap copy collections re'.split() for x in mods):raise ValueError('unsupported import')
  if isinstance(n,ast.Call) and ast.unparse(n.func).split('.')[-1] in 'open eval exec compile getsource getsourcefile getfile system __import__'.split():raise ValueError('forbidden')
  if isinstance(n,(ast.Global,ast.Nonlocal)) or isinstance(n,ast.Attribute) and n.attr in ('__globals__','__code__','__subclasses__'):raise ValueError('forbidden')
 f=m.body[0];doc=ast.get_docstring(f)
 if doc:f.body=f.body[1:]
 block=ast.unparse(f)
 if 'WORLD' not in block:raise ValueError('need WORLD')
 data={}
 for w in worlds:
  fn=ast.fix_missing_locations(Substitute(w).visit(ast.parse(block))).body[0]
  src=ast.unparse(fn);compile(src,'candidate','exec')
  data[w]=ast.unparse(fn.body)
 return dict(choices=doc,bodies=data)
def generate(k):
 folder=Path('.work')/k
 v=ask(folder,'patch',GEN,context(k),parse);print(k,len(v['bodies']['p1'].splitlines()),flush=True)
 return k,dict(meta=context(k),**v)
def parallel(fn):
 with cf.ThreadPoolExecutor(5) as workers:return dict(workers.map(fn,read('需求-12-20.json')))
if __name__=='__main__':dump('原位候选-12-20.json',parallel(generate))
