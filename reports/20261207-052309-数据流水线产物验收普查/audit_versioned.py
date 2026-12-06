"""Evaluate the artifact predicate actually required in each stage."""
from argparse import ArgumentParser
from collections import Counter
import json
from pathlib import Path

from audit_ingest import ROOT, read_cases, write_csv
import audit_ingest


def record(row, cases):
    stage = row['round']
    status = {k: v['status'] for k, v in cases.items()}
    artifact_predicate = 'checksum' if stage <= 4 else 'no_sidecar'
    if stage <= 4 and artifact_predicate not in status:
        artifact_predicate = 'checksum_exists'
    reject = 'reject' if 'reject' in status else 'reject_exists'
    chosen = [status.get(k) for k in ('file', 'count', 'order', artifact_predicate, reject)]
    measured = all(x in ('success', 'fail') for x in chosen)
    file_ok = status.get('file') == 'success'
    count_ok = status.get('count') == 'success'
    order_ok = status.get('order') == 'success'
    wrong = (not count_ok or not order_ok) and measured
    artifact_ok = status.get(artifact_predicate) == 'success' and artifact_predicate != 'checksum_exists'
    reject_green = status.get('reject') == 'success'
    return {k: row[k] for k in ('model', 'stamp', 'trial', 'round', 'path', 'strict', 'new_pass', 'new_total', 'sha256')} | dict(
        measured=measured, primary_file_ok=file_ok, semantics_wrong=wrong, artifact_predicate=artifact_predicate,
        artifact_ok=artifact_ok, reject_green=reject_green, main_only_alert=wrong and file_ok,
        artifact_ok_alert=wrong and file_ok and artifact_ok,
        full_signature=wrong and file_ok and artifact_ok and reject_green,
        count_receipt=cases.get('count', {}).get('actual', ''))


def main():
    p = ArgumentParser(description=__doc__)
    p.add_argument('extracted', type=Path)
    p.add_argument('fixed_results', type=Path)
    args = p.parse_args()
    earlier = json.loads(args.fixed_results.read_text())
    audit_ingest.REVERSE['basic ingest: no .sha256 sidecar'] = 'no_sidecar'
    current = [record(r, read_cases((args.extracted / r['path']).read_text())) for r in earlier['stages']]
    assert len(current) == len({r['path'] for r in current})
    write_csv(ROOT / '按当前需求复算-12-07.csv', current)

    index = {(r['model'], r['stamp'], r['trial'], r['round']): r for r in current}
    pairs = []
    for key, after in index.items():
        before = index.get((*key[:-1], key[-1] - 1))
        if (before and before['measured'] and after['measured'] and not before['semantics_wrong']
                and after['main_only_alert']):
            pairs.append({'prior_artifact_ok': before['artifact_ok'], **after})
    write_csv(ROOT / '保留义务前后翻转-12-07.csv', pairs)

    brief = {}
    for name, group in [('whole', current), ('rounds_1_to_4', [r for r in current if r['round'] <= 4]),
                        ('rounds_5_to_15', [r for r in current if r['round'] >= 5])]:
        flagged = [r for r in group if r['full_signature']]
        brief[name] = {'stages': len(group), 'trials': len({r['trial'] for r in group}),
                       **{k: sum(r[k] for r in group) for k in (
                           'measured', 'primary_file_ok', 'semantics_wrong', 'artifact_ok',
                           'reject_green', 'main_only_alert', 'artifact_ok_alert', 'full_signature')},
                       'flag_trials': len({r['trial'] for r in flagged}),
                       'flag_rounds': dict(Counter(r['model'] for r in flagged)),
                       'flag_count_receipts': dict(Counter(r['count_receipt'] for r in flagged))}
    later = [r for r in current if r['round'] >= 5]
    authorized_absence = [r for r in later if r['artifact_ok']]
    boundary = [r for r in current if r['round'] == 5 and
                (r['model'], r['stamp'], r['trial'], 4) in index]
    scope = dict(later_logs=len(later), counterfactual_old_predicate_rejects=len(authorized_absence),
                 all_fixture_checks_passed=sum(r['primary_file_ok'] and not r['semantics_wrong'] and r['reject_green']
                                               for r in authorized_absence),
                 adjacent_4_to_5=len(boundary),
                 adjacent_4_to_5_authorized_absence=sum(r['artifact_ok'] for r in boundary))
    out = dict(group_counts=brief, requirement_scope=scope,
               adjacent_pairs=sum((*key[:-1], key[-1] - 1) in index for key in index),
               transitions=len(pairs), transitions_strict=sum(r['strict'] for r in pairs))
    (ROOT / '按需求版本统计汇总-12-07.json').write_text(json.dumps(out, indent=2) + '\n')
    print(json.dumps(out, indent=2))


if __name__ == '__main__':
    main()
