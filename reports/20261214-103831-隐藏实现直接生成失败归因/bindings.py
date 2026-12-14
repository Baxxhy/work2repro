from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import sys,json
root=Path('native-lite-20261208-190403-aligned/output/runs/2026-12-08__11-09-15__hidden-lite100')
vis=Path('visible-matched-20261208-220559/output/runs/2026-12-08__14-05-15__visible-matched-lite100')
model='local_codex_gpt-6-luna'
def read(p):
    return json.loads(p.read_text())
def code(r,k):
    c=read(r/'baseline_output'/model/(k+'.json'))['certificates']
    return next(iter(c.values()))['code']
import ast
def grab(x):
    name,k=x
    text=code(root if name=='h' else vis,k)
    bindings=[]
    for n in ast.parse(text).body:
        if isinstance(n,(ast.Assign,ast.AnnAssign)) and any(isinstance(t,ast.Name) and t.id=='target' for t in getattr(n,'targets',[getattr(n,'target',None)])):
            bindings.append(ast.unparse(n.value))
        elif isinstance(n,ast.ImportFrom):
            for item in n.names:
                if item.asname=='target': bindings.append((n.module or '')+'.'+item.name)
        elif isinstance(n,ast.FunctionDef) and n.name=='target':bindings.append('wrapper:'+ast.unparse(n)[:240])
    return name,k,bindings
tasks=[(name,p.stem) for name,r in [('h',root),('v',vis)] for p in sorted((r/'baseline_output'/model).glob('*.json'))]
with ThreadPoolExecutor(8) as pool:
    for result in pool.map(grab,tasks):
        print(json.dumps(result),flush=True)
