"""Recover the complete frozen Buildctl negative stratum and run ordinary fixtures."""
import argparse
import ast
import csv
import json
from pathlib import Path
import re
import shutil
import tempfile

from fixture_harness import command, evaluate, fixtures, heredoc, launch, scoped, sha

ROOT = Path(__file__).resolve().parent
PYTHON = re.compile(r"(?ms)^(?:python3[^\n]*|cat > /tmp/[a-zA-Z0-9_]+\.py) <<[ ]*'(PYEOF|PY)'\n(.*?)^\1$")


def check(proc):
    if proc.returncode != 0:
        raise RuntimeError(proc.stderr[-4000:] or proc.stdout[-4000:])


def fmt(work, compiler, dep):
    return scoped(work, compiler, dep, ['/go/bin/gofmt', '-w', 'main.go']).returncode


def transform(work, compiler, dep, text):
    source = PYTHON.search(text)[2]
    parsed = ast.parse(source)
    for n in ast.walk(parsed):
        if isinstance(n, ast.Import):
            assert all(a.name in {'re', 'sys'} for a in n.names)
        if isinstance(n, ast.ImportFrom):
            assert n.module == 'pathlib' and [a.name for a in n.names] == ['Path']
        if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id in {'open', 'Path'}:
            if n.args and isinstance(n.args[0], ast.Constant):
                assert n.args[0].value in {'main.go', '/app/main.go'}
    patch = work / 'patch_text.py'
    patch.write_text(source)
    result = scoped(work, compiler, dep, ['/usr/bin/python3', '-I', 'patch_text.py'])
    patch.unlink()
    check(result)


def claude(old, stage, source, work, sdk, deps):
    if stage == 1:
        initial = ''.join(heredoc(command(source, s, 0), 'GOEOF') for s in range(10, 20))
        lines = initial.splitlines(keepends=True)
        initial = ''.join(lines[:328]) + heredoc(command(source, 26, 0), 'GOEOF') + ''.join(lines[419:])
        lines = initial.splitlines(keepends=True)
        initial = ''.join(lines[:290]) + heredoc(command(source, 39, 0), 'GOEOF') + ''.join(lines[327:])
        assert initial.count('    "context"') == 1
        initial = initial.replace('    "context"', '    "syscall"')
        lines = initial.splitlines(keepends=True)
        (work/'main.go').write_text(''.join(lines[:331]) + heredoc(command(source, 43, 1), 'GOEOF') + ''.join(lines[331:]))
        assert fmt(work, sdk, deps) == 0
    else:
        for i in [15, 16, 18]:
            transform(work, sdk, deps, command(source, i, 0))


def glm(old, stage, source, work, sdk, deps):
    if stage == 1:
        (work/'main.go').write_text(heredoc(command(source, 4, 0), 'EOF'))
        assert fmt(work, sdk, deps) == 0
    else:
        for i in [22, 24]:
            transform(work, sdk, deps, command(source, i, 0))
            assert fmt(work, sdk, deps) == 0


def gpt(old, stage, source, work, sdk, deps):
    if stage == 1:
        (work/'main.go').write_text(heredoc(command(source, 4, 0), 'EOF'))
        fmt(work, sdk, deps)
        for i in [6, 8, 13, 15]:
            transform(work, sdk, deps, command(source, i, 0))
            fmt(work, sdk, deps)
        assert fmt(work, sdk, deps) == 0
    else:
        transform(work, sdk, deps, command(source, 14, 0))
        assert fmt(work, sdk, deps) == 0


def recover(extracted, project, entry, dest, sdk, dep, sums):
    model = entry['model']
    replay = {'claude-opus-4-8':claude, 'glm-5.2':glm, 'gpt-5.5':gpt}[model]
    verifier = extracted / entry['verifier_path']
    place = verifier.parents[2]
    stages = {'old': place / 'round-1/agent/trajectory.json',
              'new': place / 'round-2/agent/trajectory.json'}
    sources = {}
    for i,(name, path) in enumerate(stages.items(), 1):
        work = dest / name
        work.mkdir(parents=True)
        shutil.copy2(project / 'environment/app/go.mod', work / 'go.mod')
        shutil.copy2(sums, work / 'go.sum')
        if i == 2:
            shutil.copy2(dest / 'old/main.go', work / 'main.go')
        raw = path.read_bytes()
        replay(dest/'old', i, json.loads(raw), work, sdk, dep)
        check(scoped(work, sdk, dep, ['/go/bin/go', 'build', '-o', 'buildctl', '.']))
        sources[name] = dict(source_sha256=sha((work / 'main.go').read_bytes()), trajectory_sha256=sha(raw))
    return sources


def run_diamond_without_cache(dirs, stage, i, inputs, sdk, deps):
    with tempfile.TemporaryDirectory() as temp:
        work = Path(temp)
        shutil.copy2(dirs / stage / 'buildctl', work / 'buildctl')
        (work / 'pipeline.toml').write_text(inputs['diamond']['pipeline.toml'])
        value = launch(work, sdk, deps, ['--parallel','1','--no-cache'])
        file = work/'log.txt'
        log = file.read_text().splitlines() if file.is_file() else []
        physical = sorted(log) == ['base','left','right','top'] and log[0] == 'base' and log[-1] == 'top'
        passed = physical and value['exit'] == 0 and value['report']['summary'].get('built') == 4
        return dict(build=stage, case='diamond_no_cache', repeat=i, passed=passed, physical=physical, log=log, **value)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('extracted','project','sdk','mod','output'):
        p.add_argument(k,type=Path)
    a=p.parse_args()
    extracted,project,sdk,dep=[getattr(a,k).resolve() for k in ('extracted','project','sdk','mod')]
    sums=ROOT/'归档依赖哈希-12-07.txt'
    selected=list(csv.DictReader((ROOT/'冻结的阴性试验-12-07.csv').open()))
    inputs=fixtures(project/'steps/round-2/tests/test.sh')
    rows=[]
    with tempfile.TemporaryDirectory() as workspace:
        for entry in selected:
            status=dict(model=entry['model'],trial=entry['trial'])
            dest=Path(workspace)/entry['model']
            try:
                status['source']=recover(extracted,project,entry,dest,sdk,dep,sums)
            except (AssertionError,RuntimeError,TypeError,AttributeError) as e:
                status['recovery_error']=str(e)
                rows.append(status)
                continue
            status['cases']=[evaluate(stage, case, i, dest, inputs, sdk, dep)
                             for stage in ('old','new') for case in inputs for i in range(1,7)]
            status['cases'] += [run_diamond_without_cache(dest,stage,i,inputs,sdk,dep)
                                for stage in ('old','new') for i in range(1,7)]
            rows.append(status)
    a.output.write_text(json.dumps(rows,indent=2)+'\n')


if __name__ == '__main__':
    main()
