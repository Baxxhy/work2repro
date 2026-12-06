"""Add narrowly specified literal Python writes and explicit shell output arguments."""
import ast
from collections import Counter, defaultdict
from functools import lru_cache
import io
import json
import re
from pathlib import Path

import trace_inputs as original

PYTHON=re.compile(r"^\s*python3?\s*(?:-\s*)?<<-?\s*['\x22]?(\w+)['\x22]?\s*$")
FILE_ARG=re.compile(r'''(?:^|\s)(?:--output|--out|--output-file)\s+(?:"([^"]+)"|'([^']+)'|([^\s;|<>]+))''')
PATH_SAFE=re.compile(r'^(?:/tmp/[^\s]+|[\w./-]+\.(?:json|csv|toml|txt|yaml|yml))$')
PREVIOUS=original.load
WINDOW=original.WINDOW
MAX_DEPTH=8


def literal(node,values):
    if isinstance(node,ast.Name) and node.id in values:
        return values[node.id]
    return ast.literal_eval(node)


def literal_files(tree):
    values={}
    found={}
    for node in tree.body:
        if isinstance(node,ast.Assign) and len(node.targets)==1 and isinstance(node.targets[0],ast.Name):
            variable=node.targets[0].id
            try:
                values[variable]=literal(node.value,values)
            except (ValueError,TypeError):
                values.pop(variable,None)
        elif isinstance(node,ast.With) and len(node.items)==1 and len(node.body)==1:
            item=node.items[0]
            call=item.context_expr
            expr=node.body[0]
            if not (isinstance(call,ast.Call) and isinstance(call.func,ast.Name) and call.func.id=='open'
                    and len(call.args)==2 and not call.keywords and isinstance(item.optional_vars,ast.Name)
                    and isinstance(expr,ast.Expr) and isinstance(expr.value,ast.Call)):
                continue
            try:
                name,mode=(literal(x,values) for x in call.args)
                if not isinstance(name,str) or not PATH_SAFE.fullmatch(name) or mode!='w':
                    continue
                write=expr.value
                method=write.func
                if not isinstance(method,ast.Attribute) or not isinstance(method.value,ast.Name):
                    continue
                receiver=item.optional_vars.id
                if method.value.id==receiver and method.attr=='write' and len(write.args)==1 and not write.keywords:
                    contents=literal(write.args[0],values)
                    if isinstance(contents,str):
                        found[name]=contents
                if (method.value.id=='json' and method.attr=='dump' and len(write.args)==2 and not write.keywords
                        and isinstance(write.args[1],ast.Name) and write.args[1].id==receiver):
                    stream=io.StringIO()
                    json.dump(literal(write.args[0],values),stream)
                    found[name]=stream.getvalue()
            except (ValueError,TypeError):
                continue
    return found


@lru_cache(maxsize=None)
def augment(path):
    script=PREVIOUS(path)
    extra=[]
    for i,line in enumerate(script.lines):
        m=PYTHON.match(line)
        if not m:
            continue
        end=next((j for j in range(i+1,len(script.lines)) if script.lines[j].strip()==m[1]),None)
        if end is None:
            continue
        try:
            tree=ast.parse('\n'.join(script.lines[i+1:end]))
        except SyntaxError:
            continue
        for name,content in literal_files(tree).items():
            extra.append(original.Fixture(name,i+1,end+1,original.sha(content)))
    return original.Script(script.lines, sorted(script.fixtures+extra,key=lambda x:x.end),script.skipped,script.defines)


def extension(script,ass):
    lowest=max(ass-1-WINDOW,0)
    seen={}
    visited=set()
    outputs=defaultdict(list)
    for i in range(lowest,ass):
        if i in script.skipped or script.lines[i].lstrip().startswith('#'):
            continue
        for m in FILE_ARG.finditer(script.lines[i]):
            outputs[original.normalize(next(x for x in m.groups() if x is not None))].append(i)

    def visit(index,depth):
        if depth<0 or index in visited or index in script.skipped or index<lowest:
            return
        visited.add(index)
        line=script.lines[index]
        for f in script.fixtures:
            if f.end<=index and original.references(line,f.path):
                last=max((x for x in script.fixtures if x.path==f.path and x.end<=index),key=lambda x:x.end)
                prior=seen.get(last.path)
                if prior is None or index+1<prior['reference']:
                    seen[last.path]=dict(path=last.path,write_line=last.begin,write_end=last.end,
                                         reference=index+1,sha256=last.sha256)
        for key in outputs:
            if not original.references(line,key):
                continue
            prior=next((p for p in reversed(outputs[key]) if p<index),None)
            if prior is not None:
                visit(prior,depth-1)
        assignment=original.DEF.match(line)
        rhs=assignment[2] if assignment else line
        for v in original.VAR.finditer(rhs):
            candidates=script.defines.get(v[1] or v[2],[])
            previous=next((p for p in reversed(candidates) if lowest<=p<index),None)
            if previous is not None:
                visit(previous,depth-1)
        if '$?' in rhs:
            previous=next((i for i in range(index-1,lowest-1,-1) if i not in script.skipped and
                           script.lines[i].strip() and not script.lines[i].lstrip().startswith('#')),None)
            if previous is not None:
                visit(previous,depth-1)
    visit(ass-1,MAX_DEPTH)
    return seen


if __name__=='__main__':
    original.ROOT=Path(__file__).resolve().parent
    original.load=augment
    original.trace=extension
    original.main()
