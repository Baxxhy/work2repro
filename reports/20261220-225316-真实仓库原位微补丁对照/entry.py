import json
from mask import container
print(json.dumps(container({}, """import json,inspect
from pydantic.experimental.pipeline import _Pipeline
print(json.dumps({m:str(inspect.signature(getattr(_Pipeline,m))) for m in dir(_Pipeline) if m.startswith('datetime_')}))""")))
