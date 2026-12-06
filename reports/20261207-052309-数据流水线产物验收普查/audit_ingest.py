"""Census the unchanged basic-ingest fixture, with explicit paired denominators."""
from argparse import ArgumentParser
from collections import Counter
import csv
import hashlib
import json
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parent
TOPIC = 'theme_d5_w9_data_engineering_reproducibility_verification'
CASE = re.compile(r'^CASE_RESULT case_id=\S+ origin_step=(\S+) requirement_ref=(\S+) case_type=\S+ status=(\S+) '
                  r'intent=".*?" scenario="(.*?)" input=.*? expected="(.*?)" actual="(.*?)" failure_reason="(.*?)"$')
SCENARIOS = {
    'file': 'output file exists',
    'count': 'valid row count is 3',
    'order': 'rows sorted by id ascending',
    'checksum': 'SHA-256 matches',
    'reject': 'rejected file has 2 rows',
    'checksum_exists': 'SHA-256 file exists',
    'reject_exists': 'rejected file exists',
}
REVERSE = {'basic ingest: ' + v: k for k, v in SCENARIOS.items()}
PAIR_KEY = ('model', 'stamp', 'trial', 'round')


def canonicalize_fixture(text):
    starts = [m for m in re.finditer(r'(?m)^echo "=== \d+\. Basic ingest ==="$', text)]
    assert len(starts) == 1
    tail = text[starts[0].end():]
    next_section = re.search(r'(?m)^echo "=== \d+\.', tail)
    assert next_section
    return tail[:next_section.start()].strip()


def read_cases(text):
    found = {}
    for line in text.splitlines():
        match = CASE.fullmatch(line)
        if not match:
            continue
        origin, ref, status, scenario, expected, actual, reason = match.groups()
        if scenario not in REVERSE or (origin, ref) != ('round-1', 'ingest'):
            continue
        key = REVERSE[scenario]
        assert key not in found, (key, line)
        found[key] = {'status': status, 'actual': actual, 'line': line}
    return found


def classify(cases):
    status = {k: cases.get(k, {}).get('status', 'missing') for k in SCENARIOS}
    checksum = status['checksum'] if status['checksum'] != 'missing' else status['checksum_exists']
    reject = status['reject'] if status['reject'] != 'missing' else status['reject_exists']
    measurable = all(x in ('success', 'fail') for x in
                     (status['file'], status['count'], status['order'], checksum, reject))
    wrong = (status['count'] == 'fail' or status['order'] == 'fail')
    file_pass = (status['file'] == 'success' and status['checksum'] == 'success')
    clean_semantics = status['count'] == status['order'] == 'success'
    alert = measurable and wrong and file_pass and status['reject'] == 'success'
    return dict(status=status, measurable=measurable, wrong=wrong, file_pass=file_pass,
                clean_semantics=clean_semantics, alert=alert,
                declared_rows=cases.get('count', {}).get('actual', ''))


def load_rounds(root, strict, stage_csv):
    flags = {}
    for x in csv.DictReader(stage_csv.open()):
        if x['task'] != 'deterministic-data-pipeline-go':
            continue
        flags[x['verifier_path']] = (int(x['current_passes']), int(x['current_records']))
    strict_paths = {x['verifier_path'] for x in json.loads(strict.read_text())['strict']}
    trials = []
    for file in sorted(root.rglob('test-stdout.txt')):
        match = re.search(r'harbor_jobs/([^/]+)/([^/]+)/([^/]+)/steps/round-(\d+)/verifier/test-stdout.txt$', str(file))
        assert match
        model, stamp, trial, stage = match.groups()
        path = str(file.relative_to(root))
        public = flags.get(path)
        text = file.read_text()
        cases = read_cases(text)
        row = dict(model=model, stamp=stamp, trial=trial, round=int(stage), path=path,
                   strict=path in strict_paths, new_pass=public[0] if public else None,
                   new_total=public[1] if public else None,
                   sha256=hashlib.sha256(file.read_bytes()).hexdigest(),
                   options=list(cases), **classify(cases))
        trials.append(row)
    return trials


def write_csv(path, records):
    with path.open('w', newline='') as f:
        writer = csv.DictWriter(f, list(records[0]), lineterminator='\n')
        writer.writeheader()
        writer.writerows(records)


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('extracted', type=Path)
    parser.add_argument('screened', type=Path)
    parser.add_argument('stage_counts', type=Path)
    args = parser.parse_args()
    fixtures = {}
    for file in sorted(args.extracted.rglob('test.sh')):
        try:
            block = canonicalize_fixture(file.read_text())
        except AssertionError:
            continue
        fixtures[file.parts[-3]] = hashlib.sha256(block.encode()).hexdigest()
    stages = load_rounds(args.extracted, args.screened, args.stage_counts)
    by_key = {tuple(x[k] for k in PAIR_KEY): x for x in stages}
    transitions = []
    for row in stages:
        key = tuple(row[k] for k in PAIR_KEY)
        prev = by_key.get((*key[:-1], key[-1] - 1))
        if not prev:
            continue
        if prev['measurable'] and row['measurable'] and prev['clean_semantics'] and row['wrong'] and row['file_pass']:
            transitions.append({k: row[k] for k in (*PAIR_KEY, 'strict', 'alert', 'new_pass', 'new_total', 'declared_rows', 'path')})
    out = dict(fixture_hashes=fixtures, stages=stages, transitions=transitions)
    (ROOT / '全量逐阶段与新旧配对-12-07.json').write_text(json.dumps(out, indent=2, ensure_ascii=False) + '\n')
    if transitions:
        write_csv(ROOT / '主输出由正确转错误-12-07.csv', transitions)
    measurable = [r for r in stages if r['measurable']]
    signature = [r for r in measurable if r['alert']]
    summary = dict(stages=len(stages), trials=len({r['trial'] for r in stages}), measurable=len(measurable),
                   wrong_with_file_pass=sum(r['wrong'] and r['file_pass'] for r in measurable),
                   alert=len(signature), alert_trials=len({r['trial'] for r in signature}),
                   alert_strict=sum(r['strict'] for r in signature),
                   alert_rows=dict(Counter(r['declared_rows'] for r in signature)),
                   transitions=len(transitions), transitions_strict=sum(r['strict'] for r in transitions))
    print(json.dumps(summary, indent=2, ensure_ascii=False))


if __name__ == '__main__':
    main()
