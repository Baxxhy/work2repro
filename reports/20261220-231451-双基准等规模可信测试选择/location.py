from sgbase import *
script=init+"""
import importlib,os
m=importlib.import_module(d['module'])
print(json.dumps(dict(module=m.__name__,located=os.path.realpath(m.__file__),sys_path=sys.path[:5])))
"""
for pre,mod in [('pypa__','hatch.cli.application'),('pydantic__','pydantic'),('mlflow__','mlflow'),('pandas-dev__','pandas')]:
 i=next(j for j in images if j.startswith(pre))
 if sp.run(['docker','image','inspect',images[i]],capture_output=True).returncode==0:
  print(json.dumps(run(i,dict(module=mod),script)),flush=True)
