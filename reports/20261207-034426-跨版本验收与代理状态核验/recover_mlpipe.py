"""Reconstruct mlpipe source through documented complete writes and text edits."""
import argparse
import ast
import hashlib
import json
from pathlib import Path
import shlex
import subprocess
from textwrap import dedent


def command(trace,step,call=0):
    return trace["steps"][step]["tool_calls"][call]["arguments"]["keystrokes"]


def heredoc(raw,mark):
    body=raw.split("\n",1)[1]
    code,sep,end=body.rpartition("\n"+mark)
    assert sep and not end.strip()
    return code+"\n"


def edits(raw,source):
    tree=ast.parse(raw)
    strings={}
    for s in tree.body:
        if isinstance(s,ast.Assign) and all(isinstance(t,ast.Name) for t in s.targets):
            if isinstance(s.value,ast.Constant) and isinstance(s.value.value,str):
                strings[s.targets[0].id]=s.value.value
                continue
            if isinstance(s.value,ast.Call) and isinstance(s.value.func,ast.Attribute) and s.value.func.attr=="replace":
                assert isinstance(s.value.func.value,ast.Name) and s.value.func.value.id=="content"
                args=[strings[arg.id] if isinstance(arg,ast.Name) else ast.literal_eval(arg) for arg in s.value.args]
                source=source.replace(*args)
    return source


def sed(raw,source):
    words=shlex.split(raw)
    assert words[:2]==["sed","-i"] and words[-1]=="main.go" and words[2].startswith("s/")
    return subprocess.run(["sed","--sandbox","-e",words[2]],input=source,text=True,capture_output=True,
                          check=True,timeout=2).stdout


def snippets(raw):
    return shlex.split(raw)[2].strip()


def first(trace):
    go="".join(heredoc(command(trace,i),"EOF") for i in (11,12,14,15,16,17,18,19,20,21))
    p0=sed(command(trace,24),go)
    for i,code in ((31,snippets(command(trace,31))),(32,snippets(command(trace,32))),
                   (33,heredoc(command(trace,33),"ENDSCRIPT")),(35,snippets(command(trace,35))),
                   (39,heredoc(command(trace,39),"ENDSCRIPT"))):
        p0=edits(code,p0)
    for n in (0,1):
        p0=sed(command(trace,42,n),p0)
    return p0


def second(trace,source):
    body=ast.parse(snippets(command(trace,39,1)))
    insertion=[]
    for s in ast.walk(body):
        if isinstance(s,ast.If) and ast.unparse(s.test)=="line.strip() == 'default:'":
            for stmt in s.body:
                target=stmt.value
                value=target.args[0]
                if isinstance(value,ast.Constant):
                    insertion.append(value.value)
    expect='Commands: validate, plan, run, report, artifacts'
    source=source.replace(expect,expect+", compare")
    source="".join(("".join(insertion) if line.strip()=="default:" else "")+line
                  for line in source.splitlines(keepends=True))
    script=ast.parse(heredoc(command(trace,41),"ENDOFSCRIPT"))
    code=[s for s in script.body if isinstance(s,ast.Assign) and s.targets[0].id=="code"]
    assert len(code)==1 and ast.unparse(code[0].value.func)=="textwrap.dedent"
    source+=dedent(ast.literal_eval(code[0].value.args[0]))
    return edits(snippets(command(trace,50)),source)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("round1",type=Path)
    p.add_argument("round2",type=Path)
    p.add_argument("builds",type=Path)
    args=p.parse_args()
    r1=first(json.loads(args.round1.read_bytes()))
    r2=second(json.loads(args.round2.read_bytes()),r1)
    for name,body in (("round1",r1),("round2",r2)):
        directory=args.builds/name
        directory.mkdir(parents=True,exist_ok=True)
        (directory/"main.go").write_text(body)
        print(name,hashlib.sha256(body.encode()).hexdigest(),len(body.splitlines()))


if __name__=="__main__":
    main()
