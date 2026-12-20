"""Resolve homonymous test methods by the actual added lines in the unified diff."""
import ast,re

def changed_owners(source, patch, filename):
    active=False
    line=None
    added=set()
    for raw in patch.splitlines():
        if raw.startswith('diff --git '):
            active=False
            line=None
        elif raw.startswith('+++ b/'):
            active=raw[6:].strip()==filename
            line=None
        elif active and raw.startswith('@@ '):
            match=re.match(r'@@ -[0-9,]+ \+(\d+)',raw)
            line=int(match[1]) if match else None
        elif line is not None and raw.startswith(('+',' ')):
            if raw.startswith('+') and raw[1:].strip():added.add(line)
            line+=1
    methods={}
    for cls in ast.parse(source).body:
        if not isinstance(cls,ast.ClassDef):continue
        for method in cls.body:
            if isinstance(method,(ast.FunctionDef,ast.AsyncFunctionDef)):
                start=min([method.lineno]+[v.lineno for v in method.decorator_list])
                hit=any(start<=n<=method.end_lineno for n in added)
                methods.setdefault(method.name,[]).append((cls.name,hit))
    return {name:[cls for cls,hit in values if hit] for name,values in methods.items()
            if len(values)>1 and any(hit for cls,hit in values)}
