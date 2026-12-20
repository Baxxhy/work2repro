from formal import *
from duel import plan
GEN="""Implement a tiny independent public API simulator for the documented operation used by this observation. Return only executable pure Python defining def install(broken): where broken is a bool. Inside install create the minimum Python API stubs, using types.ModuleType, assigning all necessary pydantic modules and submodules to sys.modules (including parent attributes). No real pydantic or dependencies exist. Only stdlib. Provide the actual relevant public names, positional and keyword signatures, protocol behavior and observable outputs using independent reasoning from the requirement. Avoid inventing methods to match a possibly erroneous observation. Implement enough of the public API around the decision point that a CORRECT observation would work, even when the provided code uses a wrong protocol. No looking at files, test names, call stack, scenario index, or network. Use documented defaults. With broken=False provide best justified correct behavior. With broken=True introduce ONE semantic fault on the central requirement, leaving all other behavior unchanged. Do not disable imports or just raise errors as the mutation. No access to the test predicate. All logic local to install, under 100 lines. sys is allowed only for sys.modules. Never call install yourself."""
def parse_sim(s):
 s=re.sub(r'^\x60{3}(?:py|python)?\s*|\s*\x60{3}$','',s.strip())
 m=ast.parse(s);compile(m,'proxy','exec')
 if len(m.body)!=1 or not isinstance(m.body[0],ast.FunctionDef) or m.body[0].name!='install' or ast.unparse(m.body[0].args)!='broken' or m.body[0].decorator_list:raise ValueError('only def install(broken) with local imports')
 for n in ast.walk(m):
  mods=[a.name for a in n.names] if isinstance(n,ast.Import) else [n.module] if isinstance(n,ast.ImportFrom) else []
  if any(a not in 'datetime json sys inspect typing types collections enum dataclasses textwrap functools re warnings copy'.split() for a in mods):raise ValueError('unsupported module')
  if isinstance(n,ast.Call) and ast.unparse(n.func).split('.')[-1] in 'open system eval exec compile getsource __import__ exit'.split():raise ValueError('forbidden')
  if isinstance(n,ast.Attribute) and isinstance(n.value,ast.Name) and n.value.id=='sys' and n.attr!='modules':raise ValueError('only sys.modules')
 return ast.unparse(m)
def generate(k,r):
 if not k.startswith('test_'):return
 p=plan(k,True)
 ask(Path('.work')/k,'simulate',GEN,dict(r,observer=without(p['src'],'accept'),public=(surface(True) if needs(k) else surface())[k]['public'],metadata=read('公开签名-12-20.json')),parse_sim)
if __name__=='__main__':launch(generate)
