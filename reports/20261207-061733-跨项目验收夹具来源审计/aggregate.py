"""Join archived input receipts to the static results without treating missing as equal."""
import argparse
from collections import Counter, defaultdict
import csv
import hashlib
import json
from pathlib import Path

ROOT=Path(__file__).resolve().parent
KEY=('task','trial','round','origin','requirement','scenario')


def load(path):
    with path.open(newline='') as f:
        return list(csv.DictReader(f))


def count(rows):
    status=Counter(x['fixture_status'] for x in rows)
    grouped=defaultdict(set)
    unique=set()
    for row in rows:
        grouped[tuple(row[k] for k in ('task','trial','round'))].add(row['fixture_status'])
        unique.add(tuple(row[k] for k in ('task','round','origin','requirement','scenario')))
    return dict(witnesses=len(rows),unique_scenarios=len(unique),deliveries=len(grouped),
                at_least_partial=sum(s!={'no_literal_input_path'} for s in grouped.values()),
                every_row_matched=sum('no_literal_input_path' not in s and 'no_common_path' not in s for s in grouped.values()),
                **status)


if __name__=='__main__':
    a=argparse.ArgumentParser(description=__doc__)
    a.add_argument('witness_receipts',type=Path)
    a.add_argument('source_index',type=Path)
    a.add_argument('registry',type=Path)
    args=a.parse_args()
    logs={tuple(x[k] for k in KEY):x for x in load(args.witness_receipts) if x['bucket']=='strict'}
    rows=load(ROOT/'断言与静态夹具-12-07.csv')
    assert len(rows)==len(logs)==353
    pairs=[(r,logs[tuple(r[k] for k in KEY)]) for r in rows]
    archive=dict(disclosed_input=sum(x['disclosed_input']=='True' for _,x in pairs),
                 identical_expected=sum(x['same_expected']=='True' for _,x in pairs),
                 same_assertion_lines=sum(x['static_status']=='same_call_lines' for x,_ in pairs),
                 transitions_missing_recorded_inputs=sum(r['fixture_status']=='matched_path_changed' and x['disclosed_input']=='False'
                                                          for r,x in pairs))
    assert archive=={'disclosed_input':0,'identical_expected':353,'same_assertion_lines':352,
                     'transitions_missing_recorded_inputs':3}
    summary=dict(archived_fields=archive,
                 direct=count(load(ROOT/'仅直接字面追踪-12-07.csv')),
                 extended=count(rows),
                 unresolved_candidates=count([x for x in rows if x['status']=='待原生复跑']))
    (ROOT/'来源审计计数-12-07.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2)+'\n')
    hashes={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in (args.witness_receipts,args.source_index,args.registry)}
    (ROOT/'前轮输入哈希-12-07.json').write_text(json.dumps(hashes,ensure_ascii=False,indent=2)+'\n')
    groups=defaultdict(list)
    for r in rows:
        groups[r['task']].append(r)
    columns=('project','witnesses','unique_scenarios','deliveries','literal_matched','bytes_changed','not_located')
    with (ROOT/'按项目证据覆盖-12-07.csv').open('w',newline='') as f:
        w=csv.writer(f,lineterminator='\n')
        w.writerow(columns)
        for name,rs in sorted(groups.items()):
            s=count(rs)
            w.writerow([name,s['witnesses'],s['unique_scenarios'],s['deliveries'],
                        s.get('matched_without_definite_change',0)+s.get('matched_path_changed',0),
                        s.get('matched_path_changed',0),s.get('no_literal_input_path',0)])
    print(json.dumps(summary,ensure_ascii=False,indent=2))
