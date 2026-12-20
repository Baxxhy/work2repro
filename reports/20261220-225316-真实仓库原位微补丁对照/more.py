from mask import *
target=init+"""
wanted={'pydantic/fields.py':['computed_field','ComputedFieldInfo'],'pydantic/experimental/arguments_schema.py':['generate_arguments_schema'],'pydantic/experimental/pipeline.py':['datetime_tz','datetime_with_tz','datetime_tz_aware','constrain'],'pydantic/_internal/_decorators.py':['PydanticDescriptorProxy','ensure_property','unwrap_wrapped_function','get_property_return_type']}
out={}
for f,names in wanted.items():
 s=Path(f).read_text()
 vals={}
 for n in ast.walk(ast.parse(s)):
  if isinstance(n,ast.FunctionDef) and n.name in names and not any('overload' in ast.unparse(t) for t in n.decorator_list):
   vals[n.name]=dict(args=ast.unparse(n.args),line=n.lineno,end=n.end_lineno)
  if isinstance(n,ast.ClassDef) and n.name in names:vals[n.name]=[v.target.id for v in n.body if isinstance(v,ast.AnnAssign) and isinstance(v.target,ast.Name)]
 out[f]=vals
out['spans']={};file=''
for l in d['mask'].splitlines():
 if l.startswith('+++ b/'):file=l[6:]
 if l.startswith('@@') and file in wanted:out['spans'].setdefault(file,[]).append(l.split(' @@')[0])
out['hunks']=[v.split(' @@')[0] for v in d['mask'].splitlines() if v.startswith('@@')]
print(json.dumps(out))
"""
def run(g):return g,container(dict(mask=masks[g]),target)
with cf.ThreadPoolExecutor(3) as pool:print(json.dumps(dict(pool.map(run,masks))))
