"""Compare legacy stdout checks to stored numerical results and restore stdout only."""
import argparse
import json
import math
from pathlib import Path
import re
import shlex
import shutil
import struct
import tempfile

from sandbox import run

ROOT = Path(__file__).resolve().parent
CASES = {
    'pi': ('OUT1', 'OUT2', 'pi_estimate'),
    'lu': ('OUT_M1', 'OUT_M2', 'residual_norm'),
    'ttest': ('OUT_S1', 'OUT_S2', 't_statistic'),
    'ode': ('OUT_O1', 'OUT_O2', 'y0_final'),
    'qr': ('OUT_Q1', 'OUT_Q2', 'residual_norm'),
    'eigen': ('OUT_E1', 'OUT_E2', 'dominant_eigenvalue'),
    'chi': ('OUT_C1', 'OUT_C2', 'chi_squared_statistic'),
    'ks': ('OUT_K1', 'OUT_K2', 'ks_statistic'),
    'importance': ('OUT_I1', 'OUT_I2', 'integral'),
    'pi_different_seeds': ('OUT_D1', 'OUT_D2', 'pi_estimate'),
    'integral': ('INT_OUT1', 'INT_OUT2', 'integral'),
}


def check(result):
    assert result.returncode == 0, (result.returncode, result.stdout, result.stderr)
    return result.stdout


def prepare(versions, compiler):
    repaired = versions / 'round3_stdout_restored'
    shutil.copytree(versions / 'round3', repaired)
    old = (versions / 'round2/main.go').read_text()
    legacy = re.search(r'(?ms)^(\tfmt.Printf\("Values:.*?^\t\})\n\}', old)[1]
    main = repaired / 'main.go'
    content = main.read_text()
    anchor = '\tfmt.Printf("Result stored: %s\\n", id)'
    assert content.count(anchor) == 1
    main.write_text(content.replace(anchor, anchor + '\n' + legacy))
    for stage in ('round2', 'round3', 'round3_stdout_restored'):
        work = versions / stage
        check(run(work, compiler, ['/go/bin/go', 'build', '-o', 'numeriforge', '.']))


def get_commands():
    content = (ROOT / '官方数值夹具命令-12-07.txt').read_text()
    commands = {}
    wanted = {v for a, b, _ in CASES.values() for v in (a, b)}
    for name, call in re.findall(r'(?m)^([A-Z_0-9]+)=\$\((.+?) 2>&1\)$', content):
        if name in wanted:
            assert name not in commands
            commands[name] = shlex.split(call)
    assert set(commands) == wanted
    return commands


def observe(work, compiler, label, command, designated):
    output_dir = work / designated
    output_dir.mkdir()
    assert command[-2] == '--output-dir'
    result = run(work, compiler, command[:-1] + [designated])
    stdout = check(result)
    results = list(output_dir.rglob('*.json'))
    assert len(results) == 1, results
    item = json.loads(results[0].read_text())
    vector = dict(zip(item['labels'], item['values'], strict=True))
    assert vector and all(math.isfinite(v) for v in vector.values())
    value = vector.get(label)
    bits = {k: struct.pack('>d', v).hex() for k, v in vector.items()}
    recorded = [line for line in stdout.splitlines() if label in line]
    if label == 'integral' and command[3] == 'mc-integral':
        recorded = [line for line in recorded if line.startswith('  integral')]
    if command[3] == 'mc-importance-sampling':
        recorded = recorded[:1]
    third_field = '\n'.join(line.split()[2] for line in recorded if len(line.split()) >= 3)
    return dict(exit=result.returncode, observed_field=third_field, stored_value=value,
                value_bits=bits.get(label), vector_bits=bits, numeric_line=recorded, id=item['id'])


def execute(versions, compiler):
    commands = get_commands()
    records, new = [], []
    for stage in ('round2', 'round3', 'round3_stdout_restored'):
        binary = versions / stage / 'numeriforge'
        with tempfile.TemporaryDirectory() as location:
            work = Path(location)
            shutil.copy2(binary, work / 'numeriforge')
            for case, (left, right, label) in CASES.items():
                a = observe(work, compiler, label, commands[left], case + '-a')
                b = observe(work, compiler, label, commands[right], case + '-b')
                different = case == 'pi_different_seeds'
                stdout_pass = (a['observed_field'] != b['observed_field']) if different else (
                    a['observed_field'] != '' and a['observed_field'] == b['observed_field'])
                stored_pass = None
                if a['value_bits'] is not None and b['value_bits'] is not None:
                    stored_pass = (a['value_bits'] != b['value_bits']) if different else a['value_bits'] == b['value_bits']
                vector_pass = (a['vector_bits'] != b['vector_bits']) if different else a['vector_bits'] == b['vector_bits']
                for item in (a, b):
                    item.pop('id')
                records.append(dict(stage=stage, case=case, label=label, stdout_pass=stdout_pass,
                                    stored_pass=stored_pass, vector_pass=vector_pass, a=a, b=b))
            item = json.loads(next((work / 'pi-a').rglob('*.json')).read_text())
            ident = item['id']
            audit = run(work, compiler, ['./numeriforge', 'audit', ident, '--store-dir', 'pi-a'])
            export = run(work, compiler, ['./numeriforge', 'export', ident, '--store-dir', 'pi-a', '--format', 'csv'])
            lines = export.stdout.splitlines()
            header = next((i for i, s in enumerate(lines) if s in ('label,value', 'label,value\r')), None)
            metadata = ['# experiment:', '# id:', '# timestamp:', '# seed:']
            new.append(dict(stage=stage, audit=audit.returncode == 0 and f'AUDIT_PASS: {ident}' in audit.stdout,
                            csv_metadata=export.returncode == 0 and header is not None and
                            all(any(s.startswith(k) for s in lines[:header]) for k in metadata)))
    result = dict(result=records, new=new)
    return result


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('versions', type=Path)
    p.add_argument('compiler', type=Path)
    p.add_argument('output', type=Path)
    a = p.parse_args()
    versions, compiler = a.versions.resolve(), a.compiler.resolve()
    prepare(versions, compiler)
    a.output.write_text(json.dumps(execute(versions, compiler), indent=2) + '\n')
