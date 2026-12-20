from sgbase import *
script=init+"""
import inspect
from pydantic.experimental import pipeline
def public(m):
 try:return str(inspect.signature(m).return_annotation).split('[')[0].split('.')[-1]
 except (TypeError,ValueError):return None
t=pipeline._Pipeline
print(json.dumps(dict(name=t.__name__,mro=[k.__name__ for k in t.__mro__],dynamic=hasattr(t,'__getattr__'),methods={k:public(getattr(t,k)) for k in dir(t) if not k.startswith('_')},constructors={k:public(getattr(pipeline,k)) for k in dir(pipeline) if not k.startswith('_') and callable(getattr(pipeline,k))})))
"""
print(json.dumps(run(next(i for i in images if i.startswith('pydantic__')),{},script)))
