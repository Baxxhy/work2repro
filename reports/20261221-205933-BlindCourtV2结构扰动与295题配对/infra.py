"""Transport adapter for frozen runner. Extend masking only for unsupported class mappings."""
from pathlib import Path
import hashlib
root=Path(__file__).resolve().parent
src=(root/'remote.py').read_text()
expected=next(r.split()[0] for r in (root/'冻结清单-12-21.txt').read_text().splitlines() if r.endswith('  remote.py'))
assert hashlib.sha256(src.encode()).hexdigest()==expected
before="    masked=mask(root,dict(code_mapping=maps))"
after="""    try:
        masked=mask(root,dict(code_mapping=maps))
    except ValueError as e:
        if not str(e).startswith('Missing target'):raise
        # Recreate a pristine overlay before retrying a partially applied mask.
        import ast
        for m in maps:
            f=(root/m['file']).resolve()
            assert root in f.parents
            f.write_bytes((src/m['file']).read_bytes())
        expanded=[]
        for m in maps:
            if m['function']=='module-level import':continue
            tree=ast.parse((root/m['file']).read_text())
            name=m['function'].split('.')[-1]
            groups=[n for n in ast.walk(tree) if isinstance(n,ast.ClassDef) and n.name==name]
            if groups and not any(isinstance(n,(ast.FunctionDef,ast.AsyncFunctionDef)) and n.name==name for n in ast.walk(tree)):
                methods=[n for group in groups for n in group.body if isinstance(n,(ast.FunctionDef,ast.AsyncFunctionDef))]
                if not methods:raise
                expanded.extend(dict(m,function=n.name,lines=str(n.lineno)) for n in methods)
            else:expanded.append(m)
        masked=mask(root,dict(code_mapping=expanded))"""
src=src.replace(before,after)
a="        r=sp.run([sys.executable"
line=next(l for l in src.splitlines() if l.startswith(a))
src=src.replace(line,"        try:\n    "+line+"\n        except sp.TimeoutExpired:return {'error':'child timeout','items':{},'collection':[['TimeoutExpired','135s']]}")
(root/'remote_compat.py').write_text(src)
