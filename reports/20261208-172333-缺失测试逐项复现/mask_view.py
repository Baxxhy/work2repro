import ast

def mask(root,spec):
    grouped={}
    for m in spec['code_mapping']:
        if m['function']!='module-level import':
            grouped.setdefault(m['file'],[]).append(m)
    audit=[]
    for rel,maps in grouped.items():
        f=(root/rel).resolve()
        assert f.is_relative_to(root)
        source=f.read_text(); lines=source.splitlines(keepends=True)
        tree=ast.parse(source)
        nodes=[n for n in ast.walk(tree) if isinstance(n,(ast.FunctionDef,ast.AsyncFunctionDef))]
        targets=set()
        for m in maps:
            loc=int(str(m['lines']).split('-')[0]); name=m['function'].split('.')[-1]
            possible=[n for n in nodes if n.name==name]
            if not possible: raise ValueError(f"Missing target {rel} {name}")
            targets.add(min(possible,key=lambda n:max(n.lineno-loc,loc-n.end_lineno,0)))
        outer=[n for n in targets if not any(v.lineno<n.lineno<=v.end_lineno for v in targets)]
        for n in sorted(outer,key=lambda v:v.lineno,reverse=True):
            body = n.body[1:] if ast.get_docstring(n, clean=False) is not None else n.body
            if not body:
                continue
            first = body[0]
            start=first.lineno-1
            if getattr(first,'decorator_list',None): start=min(d.lineno for d in first.decorator_list)-1
            prefix=lines[start].encode()[:first.col_offset].decode()
            if start+1!=first.lineno: prefix=lines[start][:len(lines[start])-len(lines[start].lstrip())]
            lines[start:n.end_lineno]=[prefix+'raise NotImplementedError("target implementation withheld")\n']
        masked=''.join(lines); ast.parse(masked); f.write_text(masked)
        audit.extend(f'{rel}:{n.name}@{n.lineno}' for n in targets)
    assert audit
    return sorted(audit)
