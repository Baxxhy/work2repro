"""AST signatures only, no method bodies."""
import ast, json, sys, tarfile, os
from pathlib import Path

def project(text, goal):
    found=[]
    def visit(nodes,parent=''):
        for n in nodes:
            if isinstance(n, ast.ClassDef):
                visit(n.body,parent+n.name+'.')
            elif isinstance(n,(ast.FunctionDef,ast.AsyncFunctionDef)):
                if n.name in goal.split('.') or parent+n.name==goal or (parent.rstrip('.')==goal and n.name=='__init__'):
                    found.append(parent+n.name+'('+ast.unparse(n.args)+')')
    visit(ast.parse(text).body)
    return found

def signatures(d,read):
    result=[]
    for entry in d['entries']:
        path,_,name=entry.partition(':')
        try:result+=project(read(path),name)
        except (KeyError,FileNotFoundError,SyntaxError):continue
    return list(dict.fromkeys(result))

if __name__=='__main__':
    if len(sys.argv)>1:
        print(json.dumps(signatures(json.loads(sys.argv[1]),lambda f:Path(f).read_text())))
    else:
        out={}
        for k,d in json.loads(Path('.cache/public.json').read_text()).items():
            if d['benchmark']=='SG':continue
            with tarfile.open(Path(os.environ['B'])/'archives'/(str(int(k.split('-')[0]))+'.tar.gz')) as t:
                table={p.name.partition('/')[2]:p for p in t if p.isfile()}
                out[k]=signatures(d,lambda p:t.extractfile(table[p]).read().decode())
        print(json.dumps(out,indent=2))
