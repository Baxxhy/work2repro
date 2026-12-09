"""Materialize straight-line, literal-only factory cases as AST, without execution."""
import ast
import copy

def assignment_key(node):
    return isinstance(node,ast.Name) and node.id not in ('True','False','None')

class Substitute(ast.NodeTransformer):
    def __init__(self,values):
        self.values=values
    def visit_Name(self,node):
        if isinstance(node.ctx,ast.Load) and node.id in self.values:
            return ast.copy_location(copy.deepcopy(self.values[node.id]),node)
        return node
    def visit_Subscript(self,node):
        node=self.generic_visit(node)
        try:
            box=ast.literal_eval(node.value)
            if type(box) in (tuple,list,dict):
                return ast.copy_location(ast.parse(repr(box[ast.literal_eval(node.slice)]),mode='eval').body,node)
        except (TypeError,ValueError,IndexError,KeyError,SyntaxError):
            pass
        return node

def literal_cases(body,env):
    for stmt in body:
        if isinstance(stmt,ast.Assign) and len(stmt.targets)==1 and assignment_key(stmt.targets[0]):
            value=Substitute(env).visit(copy.deepcopy(stmt.value))
            ast.literal_eval(value)
            env[stmt.targets[0].id]=value
        elif isinstance(stmt,ast.For) and assignment_key(stmt.target) and not stmt.orelse:
            items=ast.literal_eval(Substitute(env).visit(copy.deepcopy(stmt.iter)))
            if type(items) not in (list,tuple) or len(items)>64: return
            for item in items:
                child=dict(env)
                child[stmt.target.id]=ast.parse(repr(item),mode='eval').body
                yield from literal_cases(stmt.body,child)
            return
        elif isinstance(stmt,ast.Expr) and isinstance(stmt.value,ast.Yield):
            case=ast.literal_eval(Substitute(env).visit(copy.deepcopy(stmt.value.value)))
            if isinstance(case,dict) and isinstance(case.get('args'),(tuple,list)) and isinstance(case.get('kwargs'),dict):
                yield case
        else: return

def factory_calls(tree):
    funcs={f.name:f for f in tree.body if isinstance(f,ast.FunctionDef)}
    if not {'build_cases','check_case'}<=funcs.keys(): return
    target=None
    for stmt in tree.body:
        if isinstance(stmt,ast.Assign) and len(stmt.targets)==1 and assignment_key(stmt.targets[0]) and stmt.targets[0].id=='target' and isinstance(stmt.value,(ast.Attribute,ast.Name)):
            target=stmt.value.attr if isinstance(stmt.value,ast.Attribute) else stmt.value.id
    if not target: return
    check=funcs['check_case']
    if len(check.args.args)!=1:return
    try:
        for i,case in enumerate(literal_cases(funcs['build_cases'].body,{})):
            if i>=64:return
            env={check.args.args[0].arg:ast.parse(repr(case),mode='eval').body}
            body=[]
            for original in check.body:
                stmt=Substitute(env).visit(copy.deepcopy(original))
                if isinstance(stmt,ast.Assign) and len(stmt.targets)==1 and assignment_key(stmt.targets[0]):
                    var=stmt.targets[0].id
                    env.pop(var,None)
                    if not isinstance(stmt.value,ast.Call):
                        try:
                            ast.literal_eval(stmt.value)
                            env[var]=stmt.value
                        except (TypeError,ValueError):pass
                for call in (n for n in ast.walk(stmt) if isinstance(n,ast.Call) and isinstance(n.func,ast.Name) and n.func.id=='target'):
                    call.func.id=target
                    args=[]
                    for arg in call.args:
                        if isinstance(arg,ast.Starred):
                            args.extend(ast.parse(repr(v),mode='eval').body for v in ast.literal_eval(arg.value))
                        else:args.append(arg)
                    call.args=args
                    kws=[]
                    for kw in call.keywords:
                        if kw.arg is None:
                            kws.extend(ast.keyword(arg=k,value=ast.parse(repr(v),mode='eval').body) for k,v in ast.literal_eval(kw.value).items())
                        else:kws.append(kw)
                    call.keywords=kws
                body.append(stmt)
            clone=copy.copy(check);clone.body=body
            yield clone
    except (KeyError,TypeError,ValueError,SyntaxError):return
