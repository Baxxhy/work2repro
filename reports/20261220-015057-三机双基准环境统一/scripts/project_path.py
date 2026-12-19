import types
def bind_project(path):
 # Resolve the package explicitly, even for a named checkout such as brt6-latest.
 import sys,importlib.util
 spec=importlib.util.spec_from_file_location('brt6',path/'__init__.py',submodule_search_locations=[str(path)])
 mod=importlib.util.module_from_spec(spec)
 sys.modules['brt6']=mod
 spec.loader.exec_module(mod)
