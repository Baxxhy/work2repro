from mask import *
test="""
import inspect,json
from pydantic.fields import ComputedFieldInfo
from pydantic.experimental.pipeline import _Pipeline
from pydantic.experimental import arguments_schema
print(json.dumps(dict(update_from_config=hasattr(ComputedFieldInfo,'_update_from_config'),timezone=hasattr(_Pipeline,'timezone'),datetime_tz_aware=hasattr(_Pipeline,'datetime_tz_aware'),generate_arguments_schema=hasattr(arguments_schema,'generate_arguments_schema'))))
"""
def check(g):return g,container(dict(mask=masks[g]),init+test)
with cf.ThreadPoolExecutor(3) as ex:d=dict(ex.map(check,masks))
d['image_metadata_only']=container({},test)
print(json.dumps(d,indent=1))
