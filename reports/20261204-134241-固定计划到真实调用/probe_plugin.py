"""Record only lengths of built-in containers, without consuming iterators."""
import inspect,json,os
from functools import wraps
from pathlib import Path
import more_itertools as pkg

def container_length(obj):
    return len(obj) if type(obj) in (list,tuple,str,range,dict,set) else None

def pytest_configure(config):
    name=os.environ['PROBE_NAME']
    fn=getattr(pkg,name)
    sig=inspect.signature(fn)
    @wraps(fn)
    def wrapped(*args,**kwargs):
        bound=sig.bind(*args,**kwargs); bound.apply_defaults()
        vals=bound.arguments
        first=next(iter(vals.values()))
        row=dict(size=container_length(first),kind=type(first).__name__,test=os.environ.get('PYTEST_CURRENT_TEST',''))
        if name=='split_before':row['maxsplit']=vals['maxsplit']
        if name=='all_unique':
            key=vals['key']
            row['keytype']=type(key).__name__
            row['keyname']=getattr(key,'__name__',None)
        if name=='interleave_evenly':row['lengths_supplied']=vals['lengths'] is not None
        with Path('calls.jsonl').open('a') as f:f.write(json.dumps(row,default=str)+'\n')
        return fn(*args,**kwargs)
    setattr(pkg,name,wrapped)
