from sgbase import *
script=init+"""
import os,importlib
paths={}
for path in ['/root/my_repo','/testbed']:
 paths[path]=[os.path.realpath(path),os.listdir(path)[:35],sp.getoutput('git -C '+path+' rev-parse HEAD'),sp.getoutput('git -C '+path+' status -uno --short')[:350]]
sys.path[:0]=['/root/my_repo/src','/root/my_repo']
mod=importlib.import_module(d['module'])
paths['module']=os.path.realpath(mod.__file__)
print(json.dumps(paths))
"""
for pre,mod in [('pypa__','hatch.cli.application'),('pandas-dev__','pandas')]:
 i=next(j for j in images if j.startswith(pre))
 print(json.dumps(run(i,dict(module=mod),script)),flush=True)
