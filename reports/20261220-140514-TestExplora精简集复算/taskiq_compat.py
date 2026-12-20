"""Container-only pytest plugin. Resolve one legacy module's Pydantic dependency."""
import builtins
import importlib.machinery
import sys
import pydantic.v1
legacy='taskiq.scheduler.scheduled_task.v1'
modern='taskiq.scheduler.scheduled_task.v2'
def scoped_import(name, globals=None, locals=None, fromlist=(), level=0):
    if name=='pydantic' and not level and fromlist and globals and globals.get('__name__')==legacy:
        return pydantic.v1
    return builtins.__import__(name,globals,locals,fromlist,level)
class Loader(importlib.machinery.SourceFileLoader):
    def exec_module(self,module):
        module.__builtins__=dict(vars(builtins),__import__=scoped_import)
        super().exec_module(module)
class Route:
    def find_spec(self,fullname,path,target=None):
        if fullname==legacy:
            spec=importlib.machinery.PathFinder.find_spec(fullname,path)
            spec.loader=Loader(fullname,spec.origin)
            return spec
sys.meta_path.insert(0,Route())
def pytest_collection_finish(session):
    assert issubclass(sys.modules[legacy].ScheduledTask,pydantic.v1.BaseModel)
    assert issubclass(sys.modules[modern].ScheduledTask,pydantic.BaseModel)
def pytest_report_header(config):
    return 'Taskiq with scoped Pydantic v1 and v2'
