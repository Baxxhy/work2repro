"""Natural language to an executable, parameterized test. No evaluator feedback."""
from agent import ask,ast,json,re,launch,Path
DESIGN="""You are the scenario designer. Review previous tests as fallible drafts. Generate a NEW executable Python test family for this public requirement. You may change API binding, setup and observations to exercise the actual project, including edge cases the draft missed. Choose two independent input dimensions, each with FOUR interesting settings. Maximize likelihood of detecting plausible incorrect implementations. Prefer valid combinations targeting the exact public entry point. Produce a module containing only optional imports and exactly ONE top-level function def check(i, j): accepting two integer indices each in 0..3. ALL 16 combinations must make sense. Program the body yourself to map the two indices into concrete scenario data and expected behavior. Use both i and j. For categorical behavior they may select different scenarios or options. Do not depend on globals, external fixtures, pytest parameters, any harness or any testing utilities from the project. Test the installed API. Helpers and classes go inside check. Document each axis briefly with a docstring. Observe a meaningful outcome and use a single final Python assert against an independent expectation. No early returns, no other asserts. Never encode a prediction of which project version is installed. Avoid environment mutation and uncontrolled time. Handle required exceptions explicitly. Output ONLY Python source without fences."""
def parse(s):
 s=re.sub(r'^\x60{3}(?:py|python)?\s*|\s*\x60{3}$','',s.strip())
 m=ast.parse(s);compile(m,'family','exec')
 fs=[t for t in m.body if not isinstance(t,(ast.Import,ast.ImportFrom))]
 if len(fs)!=1 or not isinstance(fs[0],ast.FunctionDef):raise ValueError('only imports and check(i, j)')
 f=fs[0]
 if f.name!='check' or ast.unparse(f.args)!='i, j' or f.decorator_list:raise ValueError('use def check(i, j):')
 if not isinstance(f.body[-1],ast.Assert) or sum(isinstance(x,ast.Assert) for x in ast.walk(f))!=1:raise ValueError('need one final assert')
 if not {'i','j'}<={x.id for x in ast.walk(f) if isinstance(x,ast.Name) and isinstance(x.ctx,ast.Load)}:raise ValueError('use both axes')
 class Guard(ast.NodeVisitor):
  def visit_FunctionDef(self,node):pass
  def visit_ClassDef(self,node):pass
  def visit_Return(self,node):raise ValueError('early return')
  visit_Yield=visit_YieldFrom=visit_Return
 for stmt in f.body:Guard().visit(stmt)
 for x in ast.walk(m):
  modules=[a.name for a in x.names] if isinstance(x,ast.Import) else [x.module or ''] if isinstance(x,ast.ImportFrom) else []
  if any(n.split('.')[0] in 'subprocess socket ctypes requests urllib http ftplib multiprocessing'.split() for n in modules):raise ValueError('offline modules only')
  if isinstance(x,ast.Call) and ast.unparse(x.func).split('.')[-1] in 'exec eval compile __import__ system popen getsource getenv skip xfail'.split():raise ValueError('disallowed call')
 return ast.unparse(m)+'\n'
def design(folder,row):
 return ask(folder,'family',DESIGN,{k:row[k] for k in ('text','context','seed')},parse)
def first(d,row):
 k=row['key']
 try:design(d/k,row);print('ready',k,flush=True)
 except Exception as e:print('failed',k,type(e).__name__,flush=True)
if __name__=='__main__':launch(first)
