import ast
from pathlib import Path

def project(src, focus=()):
    tree=compile(src,'<contract>','exec',ast.PyCF_ONLY_AST)
    def body(nodes,cls=False):
        for n in nodes:
            if isinstance(n,(ast.FunctionDef,ast.AsyncFunctionDef)):
                doc=ast.get_docstring(n,clean=False)
                n.body=([n.body[0]] if doc is not None else [])+[ast.Expr(ast.Constant(...))]
                yield n
            elif isinstance(n,ast.ClassDef):
                n.body=list(body(n.body,True)) or [ast.Expr(ast.Constant(...))]
                yield n
            elif isinstance(n,(ast.Import,ast.ImportFrom)):
                yield n
            elif isinstance(n,(ast.Assign,ast.AnnAssign)):
                fields=n.targets if isinstance(n,ast.Assign) else [n.target]
                if all(isinstance(f,ast.Name) and (cls or f.id=='__all__' or f.id.isupper() and not f.id.startswith('_')) for f in fields):yield n
            elif isinstance(n,ast.If):
                yield from body(n.body,cls)
                yield from body(n.orelse,cls)
    class Sanitize(ast.NodeTransformer):
        def visit_Lambda(self,node):
            node.body=ast.Constant(...)
            return node
    tree.body=list(body(tree.body))
    tree=Sanitize().visit(tree)
    parts=[ast.unparse(n) for n in tree.body]
    if focus:parts.sort(key=lambda x:not any('def '+f+'(' in x or 'class '+f in x for f in focus))
    return '\n\n'.join(parts)

def headers(root,entries):
    result={}
    root=Path(root).resolve()
    for entry in entries:
        path,_,symbol=entry.partition(':')
        f=(root/path).resolve()
        if root not in f.parents or f.suffix!='.py' or not f.is_file():continue
        try:result[path]=project(f.read_text(),[e.split('.')[-1].split(':')[-1] for e in entries])[:14000]
        except (SyntaxError,UnicodeError):continue
    return result
