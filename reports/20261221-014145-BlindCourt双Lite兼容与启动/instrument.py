def transform(code,w,trace):
 import builtins,ast
 # Rewrite target call sites only. Keep imports, fixtures and pytest collection intact.
 s=w['target_symbol'].split(':')[-1]
 val=ast.literal_eval(w['value_expr'])
 b=ast.parse('_('+w['input_binding']+')',mode='eval').body
 args=tuple(ast.literal_eval(x) for x in b.args)
 kwargs={q.arg:ast.literal_eval(q.value) for q in b.keywords}
 def match(a,b):
  if type(a)!=type(b):return False
  if isinstance(a,(tuple,list)):return len(a)==len(b) and all(match(x,y) for x,y in zip(a,b))
  if isinstance(a,dict):return a.keys()==b.keys() and all(match(a[k],b[k]) for k in a)
  return a==b
 def observe(fn,/,*x,**kw):
  if match(x,args) and match(kw,kwargs):
   trace['hits']+=1
   if trace['hits']>1:trace['unknown']=True
   return val
  return fn(*x,**kw)
 builtins.__bc_observe__=observe
 class Rewrite(ast.NodeTransformer):
  def visit_Call(self,n):
   self.generic_visit(n)
   if ast.unparse(n.func)==s:
    return ast.copy_location(ast.Call(func=ast.Name(id='__bc_observe__',ctx=ast.Load()),args=[n.func,*n.args],keywords=n.keywords),n)
   return n
 tree=ast.parse(code)
 for n in tree.body:
  if isinstance(n,(ast.FunctionDef,ast.AsyncFunctionDef)) and (n.name.startswith('test_') or n.name=='check_case'):
   Rewrite().visit(n)
 return ast.unparse(ast.fix_missing_locations(tree))
