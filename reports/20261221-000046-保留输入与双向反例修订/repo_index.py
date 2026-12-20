"""Extract signature metadata from TE base archives. No execution of repository code."""
import ast,tarfile,json,re,collections,warnings,inspect,sys
from pathlib import Path as P
from agent import dump
def read(f):return json.loads(P(f).read_text())
warnings.simplefilter('ignore',SyntaxWarning)
def sign(n):
 a=n.args
 x=a.posonlyargs+a.args
 return dict(pos=[v.arg for v in x],po=len(a.posonlyargs),req=len(x)-len(a.defaults),kw=[v.arg for v in a.kwonlyargs],required=[v.arg for v,d in zip(a.kwonlyargs,a.kw_defaults) if d is None],star=bool(a.vararg),ds=bool(a.kwarg),ret=ast.unparse(n.returns) if n.returns else '',decor=[ast.unparse(z).split('(')[0] for z in n.decorator_list])
def index(k,v):
 wanted=set(re.findall('File Path: *([^\\n ]+?\\.py)',v['text']))
 source=P('../../benchmarks/testexplora-local/archives')/(str(int(k.split('-')[0]))+'.tar.gz')
 result={'files':[],'classes':{},'functions':{},'constants':[]}
 def add(d,name,z):
  if name in d:d[name]=None
  else:d[name]=z
 def walk(tree):
  for n in tree.body:
   if isinstance(n,(ast.FunctionDef,ast.AsyncFunctionDef)):add(result['functions'],n.name,sign(n))
   if isinstance(n,ast.ClassDef):
    cls=dict(bases=[ast.unparse(x).split('[')[0].split('.')[-1] for x in n.bases],methods={},attrs=[],dynamic=bool(n.decorator_list or n.keywords))
    for a in n.body:
     if isinstance(a,(ast.FunctionDef,ast.AsyncFunctionDef)):
      add(cls['methods'],a.name,sign(a))
      if a.name in ['__getattr__','__getattribute__','__new__','__init_subclass__']:cls['dynamic']=True
     if isinstance(a,(ast.Assign,ast.AnnAssign)):
      cls['attrs']+=[x.id for x in (a.targets if isinstance(a,ast.Assign) else [a.target]) if isinstance(x,ast.Name)]
    for x in ast.walk(n):
     if isinstance(x,ast.Attribute) and isinstance(x.ctx,ast.Store):cls['attrs'].append(x.attr)
    cls['attrs']=sorted(set(cls['attrs']))
    add(result['classes'],n.name,cls)
   if isinstance(n,ast.Assign):
    result['constants']+=[x.id for x in n.targets if isinstance(x,ast.Name) and x.id.isupper()]
 with tarfile.open(source) as t:
  for m in t:
   path=m.name.partition('/')[2]
   if not m.isfile() or path not in wanted:continue
   try:tree=ast.parse(t.extractfile(m).read())
   except (SyntaxError,UnicodeError):continue
   result['files'].append(path);walk(tree)
 return result
if __name__=='__main__':
 d=read('.te');r={k:index(k,v) for k,v in d.items()}
 dump('TE签名-12-21.json',r)
 print(len(r),sum(bool(x['files']) for x in r.values()))
