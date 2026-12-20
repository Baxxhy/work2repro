from mask import *
src=init+"""
import pydantic.fields as fields
from pydantic._internal import _decorators
from pydantic_core import core_schema
from pydantic.experimental import pipeline
info={}
for mod,keys in [(fields,['ComputedFieldInfo','PydanticDescriptorProxy']),(_decorators,['PydanticDescriptorProxy','ensure_property','unwrap_wrapped_function']),(core_schema,['arguments_schema','arguments_parameter','arguments_v3_schema','arguments_v3_parameter','any_schema']),(pipeline._Pipeline,['datetime_tz_aware','constrain','validate_python'])]:
 for name in keys:
  sym=getattr(mod,name,None)
  info[mod.__name__+'.'+name]=str(inspect.signature(sym))[:540] if sym else None
print(json.dumps(info))
"""
def run(g):return g,container(dict(mask=masks[g]),src)
with cf.ThreadPoolExecutor(3) as pool:print(json.dumps(dict(pool.map(run,masks))))
