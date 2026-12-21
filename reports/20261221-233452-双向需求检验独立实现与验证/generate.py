"""Generate a single test file from a requirement and optional public interface text."""
import argparse
import os
import subprocess
from pathlib import Path

from model import ask
from runner import run
from prompts import PLAN


def generate(task, folder, call=ask, **kwargs):
    """Retry a missing plan at the expense of the edit, still at most four requests."""
    offset = 0

    def allocate(path, n, instruction, context, as_json):
        nonlocal offset
        if n + offset > 4:
            return 'KEEP'
        try:
            response = call(path, n + offset, instruction, context, as_json)
        except ValueError:
            if n != 1:
                raise
            response = {}
        if n == 1 and not response.get('cases'):
            offset = 1
            return call(path, 2, 'Previously no parseable cases were returned. Return one concrete example, nonempty. '+PLAN, context, True)
        return response

    folder.mkdir(exist_ok=True, parents=True)
    return run(task, folder, 'full', call=allocate, **kwargs)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('requirement', type=Path, help='Text file with behavior and public API')
    parser.add_argument('--entry', action='append', default=[])
    parser.add_argument('--signature', action='append', default=[])
    parser.add_argument('--sg', action='store_true', help='Emit build_cases/check_case instead of pytest')
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    os.environ.pop('DOCKER_CONTEXT', None)
    os.environ['DOCKER_HOST'] = 'unix:///run/mutate-docker.sock'
    root = subprocess.check_output(['docker', 'info', '--format', '{{.DockerRootDir}}'], text=True)
    if root.strip() != '/root/lby-docker':
        raise RuntimeError('Unexpected DockerRootDir')
    task = dict(text=args.requirement.read_text(), benchmark='SG' if args.sg else 'TE',
                entries=args.entry, signatures=args.signature)
    note = generate(task, args.out)
    output = args.out / 'test_delivery.py'
    if not output.stat().st_size:
        raise SystemExit(f'No executable delivery. See {args.out / "audit.json"}')
    print(note, output)
