"""Recover two NumeriForge stages from literal source writes and explicit edits."""
import argparse
import ast
import hashlib
import json
from pathlib import Path
import re
import shutil

SHELL = {(28, 'MAIN'): 'main.go', (29, 'STORAGE'): 'storage/storage.go',
         (30, 'COMPARE'): 'compare/compare.go', (31, 'ENGINE'): 'engine/engine.go'}
LITERALS = {34: 'engine/montecarlo.go', 35: 'engine/matrix.go',
            36: 'engine/ode.go', 37: 'engine/stats.go'}


def raw(trace, step, call=0):
    s = next(x for x in trace['steps'] if x['step_id'] == step)
    return s['tool_calls'][call]['arguments']['keystrokes']


def body(text, marker):
    return re.search(rf"(?ms)^.*?<<[ ]*'{marker}'\n(.*?)^{marker}$", text)[1]


def restore(project, trace_dir, target):
    paths = {i: trace_dir / f'round-{i}/agent/trajectory.json' for i in (1, 2, 3)}
    traces = {i: json.loads(p.read_text()) for i, p in paths.items()}
    before = target / 'round2'
    shutil.copytree(project / 'environment/app', before)
    for (step, marker), name in SHELL.items():
        text = body(raw(traces[1], step), 'EOF')
        (before / name).write_text(body(text, marker))
    for step, name in LITERALS.items():
        node = next(x for x in ast.parse(body(raw(traces[1], step), 'PYEOF')).body if isinstance(x, ast.Assign))
        assert node.targets[0].id == 'content'
        (before / name).write_text(ast.literal_eval(node.value))

    patch = ast.parse(body(raw(traces[2], 19), 'EOF'))
    rules = []
    for node in patch.body:
        if not isinstance(node, ast.Assign):
            continue
        value = node.value
        if node.targets[0].id == 'content' and isinstance(value, ast.Call):
            assert value.func.attr == 'replace'
            rules.append(value.args)
    assert len(rules) == 3
    binds = {node.targets[0].id: ast.literal_eval(node.value) for node in patch.body
             if isinstance(node, ast.Assign) and isinstance(node.value, ast.Constant)}
    path = before / 'main.go'
    text = path.read_text()
    replacements = []
    for arg in rules:
        a, b = [binds[x.id] if isinstance(x, ast.Name) else ast.literal_eval(x) for x in arg]
        replacements.append(text.count(a))
        assert text.count(a) in (0, 1)
        text = text.replace(a, b)
    path.write_text(text)

    after = target / 'round3'
    shutil.copytree(before, after)
    text = body(raw(traces[3], 27), 'EOF')
    lines = text.splitlines(keepends=True)
    assert lines[7].strip() == '"strings"'
    del lines[7]
    text = ''.join(lines)
    assert re.search(r"sed -i '8d'", raw(traces[3], 29, 1))
    assert text.count('entries, err := store.List()') == 1
    assert 'ListResults(experimentFilter)' in raw(traces[3], 30)
    text = text.replace('entries, err := store.List()', 'entries, err := store.ListResults(experimentFilter)')
    (after / 'main.go').write_text(text)
    hashes = {name: {str(p.relative_to(d)): hashlib.sha256(p.read_bytes()).hexdigest()
                     for p in sorted(d.rglob('*.go'))} for name, d in [('round2', before), ('round3', after)]}
    changed = [k for k, h in hashes['round2'].items() if h != hashes['round3'][k]]
    assert changed == ['main.go'], changed
    record = dict(trajectory_sha256={i: hashlib.sha256(p.read_bytes()).hexdigest() for i,p in paths.items()},
                  stage2_matches=replacements, production_hashes=hashes, changed=changed)
    (target / 'hashes.json').write_text(json.dumps(record, indent=2)+'\n')


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('project', type=Path)
    p.add_argument('trajectory_steps', type=Path)
    p.add_argument('output', type=Path)
    a = p.parse_args()
    restore(a.project, a.trajectory_steps, a.output)
