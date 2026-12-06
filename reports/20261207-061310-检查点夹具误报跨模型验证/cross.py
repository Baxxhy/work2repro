"""Recover other implementations for the already-frozen code-by-fixture contrast."""
import argparse
import ast
import importlib.util
import json
from pathlib import Path
import re
import shlex
import shutil
import tempfile

ROOT=Path(__file__).resolve().parent
PATCH_RE=re.compile(r"(?ms)<<\s*'(PYEOF|PY|EOF)'\n(.*?)^\1$")
GOS={'main.go','mlck.go','compare.go','manifest.go','lineage.go','report.go','merge.go','drift.go'}


def common_module(path):
    spec=importlib.util.spec_from_file_location('fixture_reference',path)
    code=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(code)
    return code


def check(r):
    assert r.returncode==0,(r.returncode,r.stdout[-1200:],r.stderr[-1200:])


def text_program(work,sdk,api,source,expected_failure=None):
    tree=ast.parse(source)
    for n in ast.walk(tree):
        if isinstance(n,ast.Import):
            assert {v.name for v in n.names} <= {'os','re','sys','shutil'}
        if isinstance(n,ast.ImportFrom):
            assert n.module=='pathlib' and [v.name for v in n.names]==['Path']
        if isinstance(n,ast.Call) and isinstance(n.func,ast.Name) and n.func.id in ('open','Path','write_go_file'):
            arg=n.args[0]
            if isinstance(arg,ast.Constant):
                assert Path(arg.value).name in GOS, arg.value
    file=work/'patch_text.py'
    file.write_text(source)
    p=api.sandbox(work,sdk,['/usr/bin/python3','-I','patch_text.py'])
    file.unlink()
    if expected_failure:
        assert p.returncode!=0 and expected_failure in (p.stderr+p.stdout),(p.returncode,p.stdout,p.stderr)
    else:
        check(p)


def text_step(phase,step,index,work,sdk,api,expected_failure=None):
    raw=api.get(phase,step,index)
    if raw.startswith('python3 -c'):
        source=shlex.split(raw)[2]
    else:
        source=PATCH_RE.search(raw)[2]
    text_program(work,sdk,api,source,expected_failure)


def fmt(work,sdk,api):
    return api.sandbox(work,sdk,['/go/bin/gofmt','-w','main.go']).returncode


def sed_only(phase,step,call,work,sdk,api):
    raw=api.get(phase,step,call)
    cmd=shlex.split(raw)
    assert cmd[:2]==['sed','-i'] and Path(cmd[-1]).name in GOS
    check(api.sandbox(work,sdk,['/usr/bin/sed',*cmd[1:]]))


def restore_gpt(stages,work,sdk,api):
    r1,r2,r3,r4=stages
    main=work/'main.go'
    source=api.body(api.get(r1,3))
    # The first heredoc's terminal-injected go.mod entries were stripped by the next recorded edit.
    main.write_text(re.sub(r'\bgo\.mod\s+','',source))
    fmt(work,sdk,api)
    for phase,steps in [(r1,[7,10,11,12]),(r2,[18,21]),(r3,[12,13])]:
        for step in steps:
            text_step(phase,step,0,work,sdk,api)
            fmt(work,sdk,api)
    yield 3
    for step,i in [(9,1),(10,1),(16,0)]:
        text_step(r4,step,i,work,sdk,api)
        fmt(work,sdk,api)
    yield 4


def restore_deepseek(stages,work,sdk,api):
    r1,r2,r3,r4=stages
    for s,i in [(65,1),(66,0),(67,0)]:
        text_step(r1,s,i,work,sdk,api)
    sed_only(r1,69,1,work,sdk,api)
    for s in (26,31,36,42):
        text_step(r2,s,0,work,sdk,api)
    for s,i in [(43,1),(45,1),(51,0)]:
        sed_only(r2,s,i,work,sdk,api)
    text_step(r2,52,0,work,sdk,api)
    for s in (51,52,59,66):
        text_step(r3,s,1 if s==51 else 0,work,sdk,api)
    yield 3
    (work/'compare.go').write_text(api.body(api.get(r4,24,2),'ENDOFFILE'))
    for s in (30,33,40):
        sed_only(r4,s,0,work,sdk,api)
    yield 4


def evaluate(model,project,steps,sdk,api):
    raw=[(steps/f'round-{i}/agent/trajectory.json').read_bytes() for i in range(1,5)]
    stages=list(map(json.loads,raw))
    method={'gpt-5.5':restore_gpt,'deepseek-v4-pro':restore_deepseek}[model]
    with tempfile.TemporaryDirectory() as d:
        work=Path(d)
        src=work/'source'
        src.mkdir()
        shutil.copy2(project/'environment/app_init/go.mod',src/'go.mod')
        hashes={}
        for stage in method(stages,src,sdk,api):
            r=api.sandbox(src,sdk,['/go/bin/go','build','-o','repro-verify','.'])
            check(r)
            out=work/f'round{stage}'
            out.mkdir()
            shutil.copy2(src/'repro-verify',out/'repro-verify')
            hashes[str(stage)]={p.name:api.sha(p.read_bytes()) for p in sorted(src.glob('*.go'))}
        manifest,lineage=api.inputs(project)
        rows,controls=api.execute(work,sdk,manifest,lineage)
    return dict(model=model,source=hashes,trace_hashes=[api.sha(b) for b in raw],rows=rows,additions=controls)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('model',choices=['gpt-5.5','deepseek-v4-pro'])
    for k in ('project','steps','sdk','reference','output'):
        p.add_argument(k,type=Path)
    a=p.parse_args()
    result=evaluate(a.model,a.project.resolve(),a.steps.resolve(),a.sdk.resolve(),common_module(a.reference.resolve()))
    a.output.write_text(json.dumps(result,indent=2)+'\n')
