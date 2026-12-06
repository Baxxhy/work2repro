"""Expose duplicate executions by disabling the build cache on the diamond."""
import argparse
import json
from pathlib import Path
import shutil
import tempfile

from replay import fixtures, launch, queue_only, recover, scoped


def experiment(project, trace, sdk, deps, sums):
    _, code, _ = recover(trace)
    diamond = fixtures(project / 'steps/round-2/tests/test.sh')['diamond']['pipeline.toml']
    rows = []
    with tempfile.TemporaryDirectory() as tmp:
        build = Path(tmp)
        shutil.copy2(project / 'environment/app/go.mod', build / 'go.mod')
        shutil.copy2(sums, build / 'go.sum')
        for name, source in [('original', code), ('queue_fixed', queue_only(code))]:
            (build / 'main.go').write_text(source)
            result = scoped(build, sdk, deps, ['/go/bin/go', 'build', '-o', 'buildctl', '.'])
            assert result.returncode == 0, result.stderr
            for i in range(1, 13):
                with tempfile.TemporaryDirectory() as directory:
                    work = Path(directory)
                    shutil.copy2(build / 'buildctl', work / 'buildctl')
                    (work / 'pipeline.toml').write_text(diamond)
                    result = launch(work, sdk, deps, ['--parallel', '1', '--no-cache'])
                    log = (work / 'log.txt').read_text().splitlines()
                    rows.append(dict(build=name, repeat=i, log=log,
                                     duplicates=len(log)-len(set(log)), **result))
    return rows


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    for x in ('project', 'trace', 'sdk', 'deps', 'sums', 'output'):
        p.add_argument(x, type=Path)
    a = p.parse_args()
    rows = experiment(a.project.resolve(), a.trace.resolve(), a.sdk.resolve(), a.deps.resolve(), a.sums.resolve())
    a.output.write_text(json.dumps(rows, indent=2) + '\n')
