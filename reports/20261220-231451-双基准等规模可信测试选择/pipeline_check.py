import ast,json
from pathlib import Path
def read(p):return json.loads(Path(p).read_text())
info=read('调用链元数据-12-20.json')
def trace(src):
 m=ast.parse(src);symbols={};problems=set()
 for node in ast.walk(m):
  if isinstance(node,ast.ImportFrom) and node.module=='pydantic.experimental.pipeline':
   for x in node.names:symbols[x.asname or x.name]=x.name
 def resolve(n):
  if isinstance(n,ast.Call):
   if isinstance(n.func,ast.Name):return info['constructors'].get(symbols.get(n.func.id))
   if isinstance(n.func,ast.Attribute):
    c=resolve(n.func.value)
    if c==info['name']:
     if n.func.attr not in info['methods'] and not info['dynamic']:problems.add((n.lineno,n.func.attr))
     return info['methods'].get(n.func.attr)
 for node in ast.walk(m):resolve(node)
 return sorted(problems)
for k,p in read('调用链样例-12-20.json').items():print(k,trace(p))
