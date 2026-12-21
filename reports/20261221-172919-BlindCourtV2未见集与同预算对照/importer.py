import importlib,json,sys,os
from pathlib import Path
root=Path.cwd()
results={}
for entry in json.load(sys.stdin)['entries']:
    parts=Path(entry.split(':')[0]).parts
    name=parts[1] if parts[0] in ('src','lib') else parts[0]
    try:
        m=importlib.import_module(name)
        importlib.import_module(".".join((parts[1:] if parts[0] in ("src","lib") else parts))[:-3])
        extensions=[n for n,o in list(sys.modules.items()) if n.startswith(name+'.') and str(getattr(o,'__file__','')).endswith(('.so','.pyd'))]
        results[name]=dict(local=root in Path(m.__file__).absolute().parents,extensions=len(extensions))
    except BaseException as e:results[name]=dict(error=type(e).__name__,message=str(e).splitlines()[0][:120] if str(e) else '')
print(json.dumps(results))
