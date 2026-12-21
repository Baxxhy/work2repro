"""Remove the target bodies before any package import on the pure branch."""
import ast
def mask_entries(root,entries):
    for entry in entries:
        path,_,name=entry.partition(':')
        file=(root/path).resolve()
        if root not in file.parents or not file.is_file():continue
        mod=ast.parse(file.read_text())
        changed=False
        for node in ast.walk(mod):
            if isinstance(node,(ast.FunctionDef,ast.AsyncFunctionDef)) and node.name==name.split('.')[-1]:
                node.body=ast.parse("raise NotImplementedError('withheld')").body
                changed=True
            elif isinstance(node,ast.ClassDef) and node.name==name.split('.')[-1]:
                for child in node.body:
                    if isinstance(child,ast.FunctionDef) and child.name in ('__new__','__init__'):
                        child.body=ast.parse("raise NotImplementedError('withheld')").body
                        changed=True
        if changed:file.write_text(ast.unparse(mod)+'\n')
