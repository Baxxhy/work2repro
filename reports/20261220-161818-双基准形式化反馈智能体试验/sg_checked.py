import json,warnings,sys
from typing import Annotated
from pydantic import BaseModel,Field,computed_field,TypeAdapter,ValidationError
from pydantic.experimental.pipeline import validate_as
def run(sid,a):
 if sid in ('S6','S9'):
  d,w,v,r=a
  class Model(BaseModel):
   x:int=Field(default=v if d else ...,deprecated=w)
  if sid=='S6':
   obj=Model() if d else Model(x=v)
   for _ in range(r):
    with warnings.catch_warnings(record=True) as got:
     warnings.simplefilter('always')
     assert obj.x==v
     assert any(issubclass(m.category,DeprecationWarning) for m in got)
  else:
   for _ in range(r):
    try:Model.x
    except AttributeError:continue
    raise AssertionError('class access should fail')
 elif sid in ('S15','S20','S21','S18'):
  if sid=='S18':
   by,j,alias=a;kw=dict(alias=alias);doc=None
  else:
   use,mode,docflag=a;alias='amount' if use else None
   doc='doc value' if docflag or (sid=='S15' and not mode) else None
   attr={'S15':'description','S20':'title','S21':'examples'}[sid]
   expected=([[],[1],['中文'],[0,1,5]][mode] if sid=='S21' else [doc if sid=='S15' else 'T','Cost','示例','two words'][mode])
   kw=dict(alias=alias)
   if mode or sid!='S15':kw[attr]=expected
  def total(self)->int:return 7
  total.__doc__=doc
  decorated=computed_field(**kw)(property(total))
  class Model(BaseModel):
   total=decorated
  if sid=='S18':
   obj=Model()
   result=json.loads(obj.model_dump_json(by_alias=by)) if j else obj.model_dump(by_alias=by)
   assert result.get(alias if by else 'total')==7 and ('total' if by else alias) not in result
  else:
   props=Model.model_json_schema(mode='serialization')['properties']
   assert len(props)==1 and next(iter(props.values())).get(attr)==expected
 elif sid in ('S12','S38'):
  if sid=='S12':
   x,d,y=a
   pipeline=validate_as(int)
   if d:pipeline=pipeline.transform(lambda v:v+d)
   pipeline=pipeline.eq(y)
   value=x+d;ok=value==y;typ=int
  else:
   x,t=a;value=x;ok=x.endswith(t);typ=str
   pipeline=validate_as(str)
   method=next((name for name in ['str_ends_with','ends_with','str_endswith','endswith'] if hasattr(pipeline,name)),None)
   if method is None:raise AttributeError('no suffix API')
   pipeline=getattr(pipeline,method)(t)
  adapter=TypeAdapter(Annotated[typ,pipeline])
  try:result=adapter.validate_python(x)
  except ValidationError:assert not ok
  else:assert ok and result==value
 else:raise KeyError(sid)
def evaluate(pool):
 out={}
 for sid,allargs in pool.items():
  out[sid]=[]
  for a in allargs:
   try:run(sid,a)
   except AssertionError:status='fail'
   except Exception as e:status='error/'+type(e).__name__
   else:status='pass'
   out[sid].append(status)
 return out
